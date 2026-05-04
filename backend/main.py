"""
main.py — FAST-NUCES Library Booking API
Rooms: Research Common 1/2/3 (IDs: 34, 35, 36) — capacity 8, 1-hour slots only.
Valid slots: 08:00–17:00. 07:00 and 18:00+ blocked.
"""

from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from pymongo import MongoClient
from datetime import datetime, timedelta
from typing import Optional
import jwt
import os
import re
from bson import ObjectId

from insignia_scraper import (
    InsigniaClient,
    build_username,
    get_end_time,
    insignia_get_rooms_mock,
)

app = FastAPI(title="FAST-NUCES Library Booking API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── MongoDB ───────────────────────────────────────────────────────────────────
MONGO_URL = os.getenv("MONGO_URL", "mongodb://localhost:27017")

try:
    mongo_client = MongoClient(MONGO_URL, serverSelectionTimeoutMS=3000)
    mongo_client.server_info()
    db           = mongo_client["library_booking"]
    users_col    = db["users"]
    bookings_col = db["bookings"]
    DB_AVAILABLE = True
    print("MongoDB connected")
except Exception as e:
    print(f"MongoDB unavailable: {e} — running in memory mode")
    DB_AVAILABLE = False
    users_col = bookings_col = None

SECRET_KEY = os.getenv("SECRET_KEY", "fast_nuces_library_secret_2024")
ALGORITHM  = "HS256"

USERS_SEED = [
    {"roll_no": "24l-0584", "name": "Ahmad Arif",  "role": "admin"},
    {"roll_no": "24l-0902", "name": "Talal Ahmed", "role": "student"},
    {"roll_no": "24l-0903", "name": "Sayed Ahmed", "role": "student"},
]

_memory_bookings: list = []
_id_counter = [0]

ROLL_RE = re.compile(r"^\d{2}[A-Za-z]-\d{4}$")


def seed_database():
    if not DB_AVAILABLE:
        return
    if users_col.count_documents({}) == 0:
        users_col.insert_many(USERS_SEED)
        print("Users seeded")


seed_database()

security = HTTPBearer()


def create_token(roll_no: str, name: str, role: str) -> str:
    payload = {
        "roll_no": roll_no,
        "name":    name,
        "role":    role,
        "exp":     datetime.utcnow() + timedelta(hours=24),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        return jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")


def get_user(roll_no: str) -> Optional[dict]:
    r = roll_no.lower()
    if DB_AVAILABLE:
        return users_col.find_one({"roll_no": r}, {"_id": 0})
    return next((u for u in USERS_SEED if u["roll_no"] == r), None)


# ── Models ────────────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    roll_no:  str
    password: str


class CheckRoomsRequest(BaseModel):
    roll_no:    str
    password:   str
    date:       str   # YYYY-MM-DD
    start_time: str   # HH:MM


class BookRoomRequest(BaseModel):
    roll_no:    str
    password:   str
    room_id:    str
    room_name:  str
    date:       str
    start_time: str
    purpose:    Optional[str] = "Study"


# ── Validation ────────────────────────────────────────────────────────────────

def validate_roll(roll_no: str):
    if not ROLL_RE.match(roll_no.strip()):
        raise HTTPException(
            status_code=400,
            detail="Invalid roll number format. Use format like 24L-0584",
        )


def validate_time_slot(start_time: str):
    """
    Valid: 08:00–17:00 only (1-hour slots, ends by 18:00).
    07:00 and 18:00+ are blocked by library rules.
    """
    try:
        dt = datetime.strptime(start_time, "%H:%M")
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid time format. Use HH:MM (e.g. 10:00)"
        )
    if dt.minute != 0:
        raise HTTPException(
            status_code=400,
            detail="Bookings are only on the hour (e.g. 10:00, 11:00)"
        )
    if dt.hour < 8:
        raise HTTPException(
            status_code=400,
            detail="Earliest slot is 08:00. The 07:00 slot is not bookable."
        )
    if dt.hour > 17:
        raise HTTPException(
            status_code=400,
            detail="Latest slot is 17:00–18:00. Bookings from 18:00 onwards not allowed."
        )


# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/")
def root():
    return {
        "service": "FAST-NUCES Library Booking API",
        "portal":  "nu.insigniails.com/Library",
        "db":      "connected" if DB_AVAILABLE else "memory_mode",
        "rooms":   "Research Common 1/2/3 (IDs 34/35/36, capacity 8)",
        "slots":   "08:00–17:00, 1 hour each",
    }


@app.post("/auth/login")
async def login(req: LoginRequest):
    """
    Authenticate via Insignia PatronLogin.
    roll_no  → converted to LHE20024L-XXXX
    password → MD5 hashed before sending
    """
    roll_no = req.roll_no.strip()
    validate_roll(roll_no)

    full_username = build_username(roll_no)

    try:
        async with InsigniaClient() as ic:
            res = await ic.login(roll_no, req.password)
            if not res["success"]:
                raise HTTPException(
                    status_code=401,
                    detail=res.get("message", "Invalid credentials")
                )
    except HTTPException:
        raise
    except Exception as e:
        print(f"Insignia login error: {e}")
        raise HTTPException(
            status_code=503,
            detail="Cannot connect to university portal. Try again later."
        )

    local_user = get_user(roll_no)
    name = local_user.get("name", roll_no.upper()) if local_user else roll_no.upper()
    role = local_user.get("role", "student")       if local_user else "student"

    if DB_AVAILABLE:
        users_col.update_one(
            {"roll_no": roll_no.lower()},
            {"$set": {"roll_no": roll_no.lower(), "name": name,
                      "role": role, "insignia_user": full_username}},
            upsert=True,
        )

    token = create_token(roll_no.lower(), name, role)
    return {
        "token":           token,
        "roll_no":         roll_no.lower(),
        "name":            name,
        "role":            role,
        "insignia_user":   full_username,
        "insignia_status": "connected",
        "message":         "Logged in successfully",
    }


@app.post("/rooms/check")
async def check_rooms(req: CheckRoomsRequest, user=Depends(verify_token)):
    """
    Check available rooms for date + 1-hour slot.
    Calls Room_GetRoomBookInformationByDay for each room.
    Falls back to mock if portal unreachable.
    """
    validate_roll(req.roll_no)
    validate_time_slot(req.start_time)

    end_time = get_end_time(req.start_time)

    local_booked: set = set()
    if DB_AVAILABLE:
        docs = bookings_col.find({
            "date":       req.date,
            "start_time": req.start_time,
            "status":     "confirmed",
        })
        local_booked = {b["room_id"] for b in docs}

    rooms_result = None
    source = "local_mock"

    try:
        async with InsigniaClient() as ic:
            lr = await ic.login(req.roll_no, req.password)
            if not lr["success"]:
                raise HTTPException(
                    status_code=401,
                    detail=lr.get("message", "Invalid credentials")
                )
            rooms_result = await ic.get_available_rooms(req.date, req.start_time)
            if rooms_result and rooms_result.get("success"):
                source = "insignia_live"
    except HTTPException:
        raise
    except Exception as e:
        print(f"Insignia rooms check failed: {e} — falling back to mock")

    if not rooms_result or not rooms_result.get("success"):
        rooms_result = await insignia_get_rooms_mock(req.date, req.start_time, local_booked)

    rooms = [r for r in rooms_result.get("rooms", []) if r["room_id"] not in local_booked]

    return {
        "date":            req.date,
        "start_time":      req.start_time,
        "end_time":        end_time,
        "available_rooms": rooms,
        "total_available": len(rooms),
        "source":          source,
    }


@app.post("/bookings/create")
async def create_booking(req: BookRoomRequest, user=Depends(verify_token)):
    """Book a room for exactly 1 hour via Room_BookRoom."""
    validate_roll(req.roll_no)
    validate_time_slot(req.start_time)

    end_time = get_end_time(req.start_time)

    if DB_AVAILABLE:
        existing = bookings_col.find_one({
            "roll_no":    req.roll_no.lower(),
            "date":       req.date,
            "start_time": req.start_time,
            "status":     "confirmed",
        })
        if existing:
            raise HTTPException(
                status_code=400,
                detail="You already have a booking for this time slot"
            )

    insignia_ref = ""
    source = "local_only"

    try:
        async with InsigniaClient() as ic:
            lr = await ic.login(req.roll_no, req.password)
            if not lr["success"]:
                raise HTTPException(
                    status_code=401,
                    detail=lr.get("message", "Invalid credentials")
                )
            # Pass room_name so Insignia gets the correct title field
            br = await ic.book_room(
                req.room_id, req.room_name, req.date, req.start_time, req.purpose
            )
            if not br["success"]:
                raise HTTPException(status_code=409, detail=br["message"])
            insignia_ref = br.get("booking_ref", "")
            source = "insignia_live"
    except HTTPException:
        raise
    except Exception as e:
        print(f"Insignia booking failed: {e} — saving locally only")

    # Remove _id before insert to avoid ObjectId serialization bug
    booking = {
        "roll_no":      req.roll_no.lower(),
        "room_id":      req.room_id,
        "room_name":    req.room_name,
        "date":         req.date,
        "start_time":   req.start_time,
        "end_time":     end_time,
        "purpose":      req.purpose,
        "status":       "confirmed",
        "insignia_ref": insignia_ref,
        "booked_at":    datetime.utcnow().isoformat(),
    }

    if DB_AVAILABLE:
        result = bookings_col.insert_one(booking)
        bid = str(result.inserted_id)
        # Remove the ObjectId that MongoDB added — prevents serialization error
        booking.pop("_id", None)
    else:
        _id_counter[0] += 1
        bid = f"MEM-{_id_counter[0]:04d}"
        _memory_bookings.append({**booking, "_id": bid})

    return {
        "message": "Room booked successfully!",
        "booking": {
            "id":           bid,
            "room_id":      req.room_id,
            "room_name":    req.room_name,
            "date":         req.date,
            "start_time":   req.start_time,
            "end_time":     end_time,
            "purpose":      req.purpose,
            "status":       "confirmed",
            "insignia_ref": insignia_ref,
            "source":       source,
        },
    }


@app.get("/bookings/my")
def my_bookings(roll_no: str, user=Depends(verify_token)):
    if DB_AVAILABLE:
        docs = list(bookings_col.find(
            {"roll_no": roll_no.lower(), "status": "confirmed"},
            {"_id": 1, "room_id": 1, "room_name": 1, "date": 1,
             "start_time": 1, "end_time": 1, "status": 1, "insignia_ref": 1},
        ).sort("date", -1).limit(20))
        for d in docs:
            d["_id"] = str(d["_id"])
        return {"bookings": docs}
    return {"bookings": [
        b for b in _memory_bookings
        if b.get("roll_no") == roll_no.lower() and b.get("status") == "confirmed"
    ]}


@app.delete("/bookings/{booking_id}")
def cancel_booking(booking_id: str, user=Depends(verify_token)):
    if DB_AVAILABLE:
        try:
            r = bookings_col.update_one(
                {"_id": ObjectId(booking_id), "roll_no": user["roll_no"]},
                {"$set": {"status": "cancelled"}},
            )
            if r.matched_count == 0:
                raise HTTPException(status_code=404, detail="Booking not found")
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid booking ID")
    else:
        for b in _memory_bookings:
            if b["_id"] == booking_id and b["roll_no"] == user["roll_no"]:
                b["status"] = "cancelled"
    return {"message": "Booking cancelled"}


@app.get("/admin/all-bookings")
def all_bookings(user=Depends(verify_token)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin only")
    if DB_AVAILABLE:
        docs = list(bookings_col.find(
            {"status": "confirmed"},
            {"_id": 1, "roll_no": 1, "room_id": 1, "room_name": 1,
             "date": 1, "start_time": 1, "end_time": 1, "insignia_ref": 1},
        ).sort("date", -1))
        for d in docs:
            d["_id"] = str(d["_id"])
        return {"bookings": docs}
    return {"bookings": [b for b in _memory_bookings if b.get("status") == "confirmed"]}


@app.get("/users")
def get_users(user=Depends(verify_token)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin only")
    if DB_AVAILABLE:
        return {"users": list(users_col.find({}, {"_id": 0}))}
    return {"users": list(USERS_SEED)}


@app.get("/health")
def health():
    return {"status": "ok", "db": "connected" if DB_AVAILABLE else "memory_mode"}