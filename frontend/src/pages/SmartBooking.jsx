import { useState } from "react";
import { api } from "../api";
import RoomCard from "../components/RoomCard";
import BookingConfirmation from "../components/BookingConfirmation";

const TIME_SLOTS = [
  "07:00","08:00","09:00","10:00","11:00","12:00",
  "13:00","14:00","15:00","16:00","17:00","18:00","19:00","20:00"
];

export default function SmartBooking({ user, onLogin }) {
  const [rollNo, setRollNo] = useState(user?.roll_no || "");
  const [password, setPassword] = useState("");
  const [date, setDate] = useState(new Date().toISOString().split("T")[0]);
  const [startTime, setStartTime] = useState("10:00");
  const [endTime, setEndTime] = useState("12:00");
  const [step, setStep] = useState("form");
  const [availableRooms, setAvailableRooms] = useState([]);
  const [roomSource, setRoomSource] = useState("");
  const [confirmedBooking, setConfirmedBooking] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [authToken, setAuthToken] = useState(user?.token || "");
  const [loggedUser, setLoggedUser] = useState(user);
  const [checkLog, setCheckLog] = useState([]);

  const getEndTimeOptions = () => TIME_SLOTS.filter((t) => t > startTime);

  const addLog = (msg, type = "info") => {
    setCheckLog((prev) => [...prev, { msg, type, ts: Date.now() }]);
  };

  const handleCheckAndBook = async () => {
    setError("");
    setCheckLog([]);
    setLoading(true);
    setStep("checking");

    try {
      let token = authToken;
      let currentUser = loggedUser;

      // Step 1: Auto-login if needed
      if (!token) {
        addLog(`Authenticating ${rollNo.toUpperCase()} with Insignia portal...`, "info");
        const loginRes = await api.post("/auth/login", { roll_no: rollNo.toLowerCase(), password: password });
        token = loginRes.token;
        currentUser = loginRes;
        setAuthToken(token);
        setLoggedUser(loginRes);
        if (onLogin) onLogin(loginRes);

        const portalStatus = loginRes.insignia_status === "connected"
          ? "✓ Connected to nu.insigniails.com"
          : "⚠ Portal unreachable — using local data";
        addLog(portalStatus, loginRes.insignia_status === "connected" ? "success" : "warn");
      } else {
        addLog(`Using existing session for ${currentUser?.name}`, "success");
      }

      // Step 2: Check available rooms via Insignia
      addLog(`Checking available rooms for ${date} · ${startTime}–${endTime}...`, "info");
      const res = await api.post(
        "/rooms/check",
        { roll_no: rollNo.toLowerCase(), password: password, date, start_time: startTime, end_time: endTime },
        token
      );

      const sourceLabel = res.source === "insignia_live"
        ? "✓ Live data from Insignia portal"
        : "⚠ Using local room data (portal offline)";
      addLog(sourceLabel, res.source === "insignia_live" ? "success" : "warn");
      addLog(`Found ${res.total_available} available room(s)`, "success");

      if (res.available_rooms.length === 0) {
        setError("No rooms available for the selected time slot. Please try a different time.");
        setStep("form");
        setLoading(false);
        return;
      }

      setAvailableRooms(res.available_rooms);
      setRoomSource(res.source);
      setStep("rooms");
    } catch (err) {
      setError(err.message || "Something went wrong. Please try again.");
      setStep("form");
    } finally {
      setLoading(false);
    }
  };

  const handleBookRoom = async (room) => {
    setLoading(true);
    setError("");
    try {
      const res = await api.post(
        "/bookings/create",
        {
          roll_no: rollNo.toLowerCase(),
          password: password,
          room_id: room.room_id,
          room_name: room.name,
          date,
          start_time: startTime,
          end_time: endTime,
          purpose: "Study",
        },
        authToken
      );
      setConfirmedBooking(res.booking);
      setStep("done");
    } catch (err) {
      setError(err.message || "Failed to book room.");
    } finally {
      setLoading(false);
    }
  };

  const handleReset = () => {
    setStep("form");
    setAvailableRooms([]);
    setConfirmedBooking(null);
    setError("");
    setCheckLog([]);
  };

  const today = new Date().toISOString().split("T")[0];

  return (
    <div className="smart-booking">
      <div className="booking-header">
        <div className="header-badge">NU LIBRARY · INSIGNIA PORTAL</div>
        <h1 className="booking-headline">
          Room Booking
          <span className="headline-accent"> Assistant</span>
        </h1>
        <p className="booking-subhead">
          Enter your roll number and time — we auto-login to Insignia and check available rooms instantly.
        </p>
      </div>

      {/* Insignia portal badge */}
      <div className="portal-strip">
        <span className="portal-dot" />
        <span className="portal-text">
          Connected to <strong>nu.insigniails.com/library</strong> · Insignia v8.9.2
        </span>
      </div>

      {/* Form */}
      {(step === "form" || step === "checking") && (
        <div className="booking-card">
          <div className="card-grid">
            <div className="field-group full-width">
              <label className="field-label">ROLL NUMBER</label>
              <div className="roll-input-wrap">
                <span className="roll-prefix">⬡</span>
                <input
                  className="field-input"
                  type="text"
                  placeholder="e.g. 24L-0584"
                  value={rollNo}
                  onChange={(e) => setRollNo(e.target.value)}
                  disabled={!!loggedUser || step === "checking"}
                />
                {loggedUser && (
                  <span className="auth-badge">✓ {loggedUser.name}</span>
                )}
              </div>
            </div>

            <div className="field-group full-width">
              <label className="field-label">LIBRARY PASSWORD</label>
              <div className="roll-input-wrap">
                <span className="roll-prefix">🔑</span>
                <input
                  className="field-input"
                  type="password"
                  placeholder="Your university library password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  disabled={!!loggedUser || step === "checking"}
                />
              </div>
            </div>

            <div className="field-group">
              <label className="field-label">DATE</label>
              <input
                className="field-input"
                type="date"
                value={date}
                min={today}
                onChange={(e) => setDate(e.target.value)}
                disabled={step === "checking"}
              />
            </div>

            <div className="field-group">
              <label className="field-label">TIME SLOT</label>
              <div className="time-row">
                <select
                  className="field-select"
                  value={startTime}
                  onChange={(e) => {
                    setStartTime(e.target.value);
                    const nx = TIME_SLOTS[TIME_SLOTS.indexOf(e.target.value) + 1];
                    if (nx) setEndTime(nx);
                  }}
                  disabled={step === "checking"}
                >
                  {TIME_SLOTS.slice(0, -1).map((t) => (
                    <option key={t} value={t}>{t}</option>
                  ))}
                </select>
                <span className="time-sep">→</span>
                <select
                  className="field-select"
                  value={endTime}
                  onChange={(e) => setEndTime(e.target.value)}
                  disabled={step === "checking"}
                >
                  {getEndTimeOptions().map((t) => (
                    <option key={t} value={t}>{t}</option>
                  ))}
                </select>
              </div>
            </div>
          </div>

          {/* Live checking log */}
          {step === "checking" && checkLog.length > 0 && (
            <div className="check-log">
              {checkLog.map((l) => (
                <div key={l.ts} className={`log-line log-${l.type}`}>
                  {l.msg}
                </div>
              ))}
              {loading && <div className="log-line log-info log-pulse">Processing...</div>}
            </div>
          )}

          {error && <div className="error-msg">⚠ {error}</div>}

          <button
            className={`check-btn ${loading ? "loading" : ""}`}
            onClick={handleCheckAndBook}
            disabled={loading || !rollNo || !password || !date}
          >
            {loading ? (
              <span className="btn-loading">
                <span className="spinner" /> Checking Insignia portal...
              </span>
            ) : (
              <span>Check Available Rooms →</span>
            )}
          </button>

          <div className="auto-auth-note">
            🔒 Auto-authenticates with your university credentials — no manual portal login needed
          </div>
        </div>
      )}

      {/* Available rooms */}
      {step === "rooms" && (
        <div className="rooms-section">
          <div className="rooms-header">
            <button className="back-btn" onClick={handleReset}>← Back</button>
            <div className="rooms-info">
              <h2 className="rooms-title">Available Rooms</h2>
              <p className="rooms-meta">
                {new Date(date).toLocaleDateString("en-PK", { weekday: "short", month: "short", day: "numeric" })}
                {" · "}{startTime} – {endTime}
                {" · "}
                <span className="rooms-count">{availableRooms.length} available</span>
              </p>
              <span className={`source-badge ${roomSource === "insignia_live" ? "live" : "local"}`}>
                {roomSource === "insignia_live" ? "🟢 Live from Insignia" : "🟡 Local data"}
              </span>
            </div>
          </div>

          {error && <div className="error-msg">⚠ {error}</div>}

          <div className="rooms-grid">
            {availableRooms.map((room) => (
              <RoomCard
                key={room.room_id}
                room={room}
                onBook={() => handleBookRoom(room)}
                loading={loading}
              />
            ))}
          </div>
        </div>
      )}

      {/* Confirmation */}
      {step === "done" && confirmedBooking && (
        <BookingConfirmation
          booking={confirmedBooking}
          user={loggedUser}
          onReset={handleReset}
        />
      )}
    </div>
  );
}