import { useState, useEffect } from "react";
import { api } from "../api";

export default function MyBookings({ user }) {
  const [bookings, setBookings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [cancelling, setCancelling] = useState(null);

  const fetchBookings = async () => {
    setLoading(true);
    try {
      const res = await api.get(`/bookings/my?roll_no=${user.roll_no}`, user.token);
      setBookings(res.bookings);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchBookings(); }, []);

  const handleCancel = async (id) => {
    if (!window.confirm("Cancel this booking?")) return;
    setCancelling(id);
    try {
      await api.delete(`/bookings/${id}`, user.token);
      fetchBookings();
    } catch (e) {
      alert("Failed to cancel: " + e.message);
    } finally {
      setCancelling(null);
    }
  };

  const isPast = (date, endTime) => {
    const dt = new Date(`${date}T${endTime}`);
    return dt < new Date();
  };

  return (
    <div className="page-wrap">
      <div className="page-header">
        <h2 className="page-title">My Bookings</h2>
        <p className="page-sub">Showing active and recent room reservations</p>
      </div>

      {loading ? (
        <div className="center-msg">Loading your bookings...</div>
      ) : bookings.length === 0 ? (
        <div className="empty-state">
          <div className="empty-icon">📚</div>
          <p>No bookings yet. Head to <strong>Book Room</strong> to reserve one!</p>
        </div>
      ) : (
        <div className="bookings-list">
          {bookings.map((b) => {
            const past = isPast(b.date, b.end_time);
            return (
              <div key={b._id} className={`booking-item ${past ? "past" : ""}`}>
                <div className="booking-room-badge">{b.room_id}</div>
                <div className="booking-info">
                  <span className="booking-room-name">{b.room_name}</span>
                  <span className="booking-time">
                    {new Date(b.date).toLocaleDateString("en-PK", { month: "short", day: "numeric", year: "numeric" })}
                    {" · "}
                    {b.start_time} – {b.end_time}
                  </span>
                </div>
                <div className="booking-actions">
                  {past ? (
                    <span className="tag-past">Completed</span>
                  ) : (
                    <button
                      className="cancel-btn"
                      onClick={() => handleCancel(b._id)}
                      disabled={cancelling === b._id}
                    >
                      {cancelling === b._id ? "Cancelling..." : "Cancel"}
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
