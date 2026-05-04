export default function BookingConfirmation({ booking, user, onReset }) {
  const formatDate = (d) => new Date(d).toLocaleDateString("en-PK", {
    weekday: "long", year: "numeric", month: "long", day: "numeric"
  });

  return (
    <div className="confirmation-wrap">
      <div className="confirm-card">
        <div className="confirm-icon-wrap">
          <div className="confirm-icon">✓</div>
        </div>
        <h2 className="confirm-title">Room Booked!</h2>
        <p className="confirm-subtitle">Your booking is confirmed. See you at the library!</p>

        <div className="confirm-details">
          <div className="confirm-row">
            <span className="confirm-label">ROOM</span>
            <span className="confirm-value">{booking.room_name} ({booking.room_id})</span>
          </div>
          <div className="confirm-row">
            <span className="confirm-label">FLOOR</span>
            <span className="confirm-value">{booking.floor}</span>
          </div>
          <div className="confirm-row">
            <span className="confirm-label">DATE</span>
            <span className="confirm-value">{formatDate(booking.date)}</span>
          </div>
          <div className="confirm-row">
            <span className="confirm-label">TIME</span>
            <span className="confirm-value">{booking.start_time} – {booking.end_time}</span>
          </div>
          <div className="confirm-row">
            <span className="confirm-label">BOOKED BY</span>
            <span className="confirm-value">{user?.name} ({user?.roll_no?.toUpperCase()})</span>
          </div>
          <div className="confirm-row">
            <span className="confirm-label">CAPACITY</span>
            <span className="confirm-value">{booking.capacity} people</span>
          </div>
          <div className="confirm-row">
            <span className="confirm-label">STATUS</span>
            <span className="confirm-value status-confirmed">✓ Confirmed</span>
          </div>
        </div>

        <div className="confirm-booking-id">
          Booking ID: <code>{booking.id}</code>
        </div>

        <button className="new-booking-btn" onClick={onReset}>
          Book Another Room
        </button>
      </div>
    </div>
  );
}
