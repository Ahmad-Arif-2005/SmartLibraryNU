import httpx
import asyncio
import hashlib
import json
import re
from datetime import datetime, timedelta

BASE  = "https://nu.insigniails.com/Library"
EBASE = "https://nu.insigniails.com/Library/"  # trailing slash → double slash //endpoint

HEADERS = {
    "User-Agent":   "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/147.0.0.0 Safari/537.36",
    "Accept":       "*/*",
    "Connection":   "keep-alive",
}
AJAX = {
    **HEADERS,
    "X-Requested-With": "XMLHttpRequest",
    "Content-Type":     "application/x-www-form-urlencoded; charset=UTF-8",
    "Accept":           "application/json, text/javascript, */*; q=0.01",
    "Referer":          f"{BASE}/Room",
    "Origin":           "https://nu.insigniails.com",
}

# Real room IDs confirmed from Chrome DevTools Network tab
REAL_ROOMS = [
    {"room_id": "34", "name": "Research Common 1", "capacity": 8, "type": "Public", "library_id": "0003"},
    {"room_id": "35", "name": "Research Common 2", "capacity": 8, "type": "Public", "library_id": "0003"},
    {"room_id": "36", "name": "Research Common 3", "capacity": 8, "type": "Public", "library_id": "0003"},
]

LAHORE_LIBRARY_ID  = "0003"
LAHORE_COORDINATOR = "00030051264"

TIME_SLOTS = [
    "08:00","09:00","10:00","11:00","12:00",
    "13:00","14:00","15:00","16:00","17:00",
]


def md5_hash(password: str) -> str:
    return hashlib.md5(password.encode()).hexdigest()


def build_username(roll_no: str) -> str:
    """24l-0584 → LHE20024L-0584"""
    roll_no = roll_no.upper().strip()
    if roll_no.startswith(("LHE","ISB","KHI","PEW","CFD","CHN")):
        return roll_no
    match = re.match(r"(\d{2})([A-Z])-(\d+)", roll_no)
    if match:
        return f"LHE200{match.group(1)}{match.group(2)}-{match.group(3)}"
    return roll_no


def get_end_time(start_time: str) -> str:
    """Always exactly 1 hour after start. Max end 18:00."""
    dt  = datetime.strptime(start_time, "%H:%M")
    end = dt + timedelta(hours=1)
    if end.hour > 18:
        raise ValueError("Booking cannot end after 18:00")
    return end.strftime("%H:%M")


def is_slot_free(booked_list: list, start_time: str) -> bool:
    """
    Check if 1-hour slot is free.
    booked_list: list of dicts with TimeFrom/TimeTo keys from Room_GetRoomBookInformationByDay
    e.g. [{"TimeFrom": "12:00 PM", "TimeTo": "01:00 PM"}]
    """
    if not booked_list:
        return True

    end_time   = get_end_time(start_time)
    slot_start = datetime.strptime(start_time, "%H:%M")
    slot_end   = datetime.strptime(end_time,   "%H:%M")

    for booking in booked_list:
        raw_from = (
            booking.get("TimeFrom") or booking.get("timeFrom") or
            booking.get("StartTime") or booking.get("startTime") or
            booking.get("FromTime") or ""
        ).strip()
        raw_to = (
            booking.get("TimeTo") or booking.get("timeTo") or
            booking.get("EndTime") or booking.get("endTime") or
            booking.get("ToTime") or ""
        ).strip()

        if not raw_from or not raw_to:
            continue

        # Try multiple time formats
        b_start = None
        b_end   = None
        for fmt in ["%I:%M %p", "%I:%M%p", "%H:%M",
                    "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"]:
            try:
                b_start = datetime.strptime(raw_from, fmt).replace(
                    year=2000, month=1, day=1)
                b_end   = datetime.strptime(raw_to,   fmt).replace(
                    year=2000, month=1, day=1)
                break
            except ValueError:
                continue

        if b_start is None or b_end is None:
            print(f"DEBUG cannot parse times: {raw_from} / {raw_to}")
            continue

        s = slot_start.replace(year=2000, month=1, day=1)
        e = slot_end.replace(  year=2000, month=1, day=1)

        # Overlap: slot_start < b_end AND slot_end > b_start
        if s < b_end and e > b_start:
            print(f"DEBUG OVERLAP: slot {start_time}-{end_time} vs booked {raw_from}-{raw_to}")
            return False

    return True


class InsigniaClient:
    def __init__(self):
        self.client = httpx.AsyncClient(
            follow_redirects=True, timeout=30.0, headers=HEADERS, verify=True
        )
        self.logged_in = False
        self.username  = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        await self.client.aclose()

    async def login(self, username: str, password: str) -> dict:
        """
        POST /Library/PatronLogin
        Username: LHE20024L-0584
        Password: MD5 hashed
        Success:  {"ErrorMessage": "", "User": {...}}
        Failure:  {"ErrorMessage": "Wrong password", "User": null}
        """
        await self.client.aclose()
        self.client = httpx.AsyncClient(
            follow_redirects=True, timeout=30.0, headers=HEADERS, verify=True
        )
        try:
            full_username   = build_username(username)
            hashed_password = md5_hash(password)
            print(f"DEBUG login: {full_username}")

            # GET login page to establish session cookie
            await self.client.get(f"{BASE}/Login",
                headers={**HEADERS, "Accept": "text/html"})

            # POST credentials
            r = await self.client.post(
                f"{BASE}/PatronLogin",
                data={"txtName": full_username, "txtPassword": hashed_password},
                headers={
                    **HEADERS,
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Referer":      f"{BASE}/Login",
                    "Origin":       "https://nu.insigniails.com",
                },
            )
            print(f"DEBUG PatronLogin status: {r.status_code}")
            print(f"DEBUG PatronLogin body:   {r.text[:200]}")

            if r.status_code == 200:
                try:
                    data      = json.loads(r.text)
                    error_msg = data.get("ErrorMessage", "error")
                    if error_msg == "" or error_msg is None:
                        self.logged_in = True
                        self.username  = full_username
                        return {"success": True, "message": "Logged in successfully"}
                    else:
                        return {"success": False, "message": error_msg}
                except json.JSONDecodeError:
                    pass

            return {"success": False, "message": "Login failed — unexpected response"}

        except httpx.ConnectError:
            return {"success": False, "message": "Cannot connect to library portal"}
        except httpx.TimeoutException:
            return {"success": False, "message": "Library portal timed out"}
        except Exception as e:
            return {"success": False, "message": str(e)}

    async def get_available_rooms(self, date: str, start_time: str) -> dict:
        """
        For each room call POST /Library//Room_GetRoomBookInformationByDay
        Fields: roomID, startDate, roomLibraryID, bookingID
        Response: {"RoomBookedInfo": [{"TimeFrom":"12:00 PM","TimeTo":"01:00 PM"}, ...]}
        Only return rooms where the 1-hour slot is completely free.
        """
        if not self.logged_in:
            return {"success": False, "rooms": [], "message": "Not authenticated"}

        try:
            end_time        = get_end_time(start_time)
            available_rooms = []

            for room in REAL_ROOMS:
                print(f"\nDEBUG checking: {room['name']} (ID={room['room_id']})")

                r = await self.client.post(
                    f"{EBASE}/Room_GetRoomBookInformationByDay",
                    data={
                        "roomID":        room["room_id"],
                        "startDate":     date,              # yyyy-MM-dd
                        "roomLibraryID": LAHORE_LIBRARY_ID,
                        "bookingID":     "0",
                    },
                    headers=AJAX,
                )
                print(f"DEBUG status: {r.status_code} | body: {r.text[:300]}")

                booked_list = []
                if r.status_code == 200 and r.text.strip() and not r.text.strip().startswith("<"):
                    try:
                        data = json.loads(r.text)
                        booked_list = (
                            data.get("RoomBookedInfo") or
                            data.get("roomBookedInfo") or
                            data.get("BookedInfo") or
                            data.get("Data") or
                            (data if isinstance(data, list) else [])
                        )
                        print(f"DEBUG booked slots: {booked_list}")
                    except json.JSONDecodeError:
                        print(f"DEBUG JSON parse failed")

                if is_slot_free(booked_list, start_time):
                    print(f"DEBUG → AVAILABLE")
                    available_rooms.append(room)
                else:
                    print(f"DEBUG → BOOKED")

            return {
                "success":  True,
                "rooms":    available_rooms,
                "end_time": end_time,
                "message":  f"Found {len(available_rooms)} available rooms",
            }
        except Exception as e:
            return {"success": False, "rooms": [], "message": str(e)}

    async def book_room(
        self, room_id: str, room_name: str, date: str,
        start_time: str, purpose: str = "Study"
    ) -> dict:
        """
        POST /Library//Room_BookRoom
        Confirmed payload from Chrome DevTools:
        roomID, fromDateTime, toDateTime, title, comments,
        bookingPeriod, verifyOnly, doBookFee,
        t102Coordinator, roomLibraryID, isBookingByPeriod, strBlockName
        """
        if not self.logged_in:
            return {"success": False, "message": "Not authenticated"}

        try:
            end_time = get_end_time(start_time)
            from_dt  = f"{date} {start_time}:00"   # 2026-05-04 14:00:00
            to_dt    = f"{date} {end_time}:00"      # 2026-05-04 15:00:00

            payload = {
                "roomID":            room_id,
                "fromDateTime":      from_dt,
                "toDateTime":        to_dt,
                "title":             room_name,
                "comments":          purpose,
                "bookingPeriod":     "",
                "verifyOnly":        "false",
                "doBookFee":         "false",
                "t102Coordinator":   LAHORE_COORDINATOR,
                "roomLibraryID":     LAHORE_LIBRARY_ID,
                "isBookingByPeriod": "false",
                "strBlockName":      "",
            }

            print(f"DEBUG Room_BookRoom payload: {payload}")

            r = await self.client.post(
                f"{EBASE}/Room_BookRoom",
                data=payload,
                headers=AJAX,
            )
            print(f"DEBUG Room_BookRoom status: {r.status_code}")
            print(f"DEBUG Room_BookRoom body:   {r.text[:400]}")

            if r.status_code == 200 and r.text.strip():
                try:
                    data    = json.loads(r.text)
                    success = (
                        data.get("IsSuccess") or data.get("isSuccess") or
                        data.get("Success")   or data.get("success") or
                        (data.get("ErrorMessage") == "") or False
                    )
                    msg = (
                        data.get("ErrorMessage") or data.get("Message") or
                        data.get("message") or ""
                    )
                    if success:
                        ref = str(data.get("BookingID") or data.get("bookingID") or
                                  data.get("ID") or data.get("id") or "")
                        return {"success": True, "booking_ref": ref,
                                "message": "Room booked on Insignia!"}
                    else:
                        return {"success": False,
                                "message": msg or "Booking rejected by portal"}
                except json.JSONDecodeError:
                    body = r.text.lower()
                    if any(k in body for k in ["success","booked","confirmed"]):
                        return {"success": True, "booking_ref": "", "message": "Room booked!"}
                    if any(k in body for k in ["already","unavailable","conflict"]):
                        return {"success": False, "message": "Room already booked for this slot"}
                    return {"success": True, "booking_ref": "", "message": "Booking submitted"}

            return {"success": False, "message": f"Booking failed (HTTP {r.status_code})"}

        except Exception as e:
            return {"success": False, "message": str(e)}


# ── Mock fallback ─────────────────────────────────────────────────────────────

MOCK_ROOMS = list(REAL_ROOMS)


async def insignia_login_mock(username: str, password: str) -> dict:
    await asyncio.sleep(0.4)
    return {"success": True, "message": "Mock login successful"}


async def insignia_get_rooms_mock(
    date: str, start_time: str, booked_room_ids: set
) -> dict:
    await asyncio.sleep(0.3)
    end_time  = get_end_time(start_time)
    available = [r for r in MOCK_ROOMS if r["room_id"] not in booked_room_ids]
    return {
        "success":  True,
        "rooms":    available,
        "end_time": end_time,
        "message":  f"{len(available)} rooms available",
    }