import { useState, useEffect } from "react";
import { api } from "../api";

export default function AdminPanel({ user }) {
  const [bookings, setBookings] = useState([]);
  const [users, setUsers] = useState([]);
  const [tab, setTab] = useState("bookings");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchAll = async () => {
      setLoading(true);
      try {
        const [bRes, uRes] = await Promise.all([
          api.get("/admin/all-bookings", user.token),
          api.get("/users", user.token),
        ]);
        setBookings(bRes.bookings);
        setUsers(uRes.users);
      } catch (e) {
        console.error(e);
      } finally {
        setLoading(false);
      }
    };
    fetchAll();
  }, []);

  return (
    <div className="page-wrap">
      <div className="page-header">
        <h2 className="page-title">Admin Panel</h2>
        <p className="page-sub">Logged in as admin: {user.name}</p>
      </div>

      <div className="tab-row">
        <button className={`tab-btn ${tab === "bookings" ? "active" : ""}`} onClick={() => setTab("bookings")}>
          All Bookings ({bookings.length})
        </button>
        <button className={`tab-btn ${tab === "users" ? "active" : ""}`} onClick={() => setTab("users")}>
          Registered Users ({users.length})
        </button>
      </div>

      {loading ? (
        <div className="center-msg">Loading...</div>
      ) : tab === "bookings" ? (
        <div className="admin-table-wrap">
          <table className="admin-table">
            <thead>
              <tr>
                <th>Room</th>
                <th>Roll No</th>
                <th>Date</th>
                <th>Time</th>
              </tr>
            </thead>
            <tbody>
              {bookings.length === 0 ? (
                <tr><td colSpan={4} className="empty-cell">No bookings yet</td></tr>
              ) : bookings.map((b) => (
                <tr key={b._id}>
                  <td><span className="room-tag">{b.room_id}</span> {b.room_name}</td>
                  <td>{b.roll_no.toUpperCase()}</td>
                  <td>{new Date(b.date).toLocaleDateString("en-PK", { month: "short", day: "numeric" })}</td>
                  <td>{b.start_time} – {b.end_time}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="admin-table-wrap">
          <table className="admin-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Roll No</th>
                <th>Role</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.roll_no}>
                  <td>{u.name}</td>
                  <td>{u.roll_no.toUpperCase()}</td>
                  <td>
                    <span className={`role-badge ${u.role}`}>{u.role}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
