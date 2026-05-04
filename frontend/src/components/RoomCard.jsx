export default function RoomCard({ room, onBook, loading }) {
  const capacityLabel =
    room.capacity <= 2 ? "Solo / Pair" :
    room.capacity <= 4 ? "Small Group" :
    room.capacity <= 6 ? "Medium Group" : "Large Group";

  const floorColor = {
    "1st Floor": "#00d4aa",
    "2nd Floor": "#7c6fcd",
    "3rd Floor": "#e8a838",
  }[room.floor] || "#00d4aa";

  return (
    <div className="room-card">
      <div className="room-card-top">
        <div className="room-id-badge" style={{ borderColor: floorColor, color: floorColor }}>
          {room.room_id}
        </div>
        <span className="room-floor" style={{ color: floorColor }}>{room.floor}</span>
      </div>
      <h3 className="room-name">{room.name}</h3>
      <div className="room-details">
        <div className="room-detail">
          <span className="detail-icon">👥</span>
          <span>Capacity: {room.capacity}</span>
        </div>
        <div className="room-detail">
          <span className="detail-icon">🏷</span>
          <span>{capacityLabel}</span>
        </div>
      </div>
      <div className="room-status">
        <span className="status-dot" /> Available
      </div>
      <button
        className="book-room-btn"
        onClick={onBook}
        disabled={loading}
        style={{ "--accent": floorColor }}
      >
        {loading ? "Booking..." : "Book This Room →"}
      </button>
    </div>
  );
}
