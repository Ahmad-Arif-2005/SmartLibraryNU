import { useState, useEffect } from "react";
import SmartBooking from "./pages/SmartBooking";
import MyBookings from "./pages/MyBookings";
import AdminPanel from "./pages/AdminPanel";
import "./App.css";

export default function App() {
  const [user, setUser] = useState(null);
  const [activePage, setActivePage] = useState("book");

  useEffect(() => {
    const stored = localStorage.getItem("library_user");
    if (stored) setUser(JSON.parse(stored));
  }, []);

  const handleLogin = (userData) => {
    localStorage.setItem("library_user", JSON.stringify(userData));
    setUser(userData);
  };

  const handleLogout = () => {
    localStorage.removeItem("library_user");
    setUser(null);
    setActivePage("book");
  };

  return (
    <div className="app-root">
      {user && (
        <nav className="nav-bar">
          <div className="nav-brand">
            <span className="nav-logo">⬡</span>
            <span className="nav-title">FAST Library</span>
          </div>
          <div className="nav-links">
            <button
              className={`nav-btn ${activePage === "book" ? "active" : ""}`}
              onClick={() => setActivePage("book")}
            >
              Book Room
            </button>
            <button
              className={`nav-btn ${activePage === "mybookings" ? "active" : ""}`}
              onClick={() => setActivePage("mybookings")}
            >
              My Bookings
            </button>
            {user.role === "admin" && (
              <button
                className={`nav-btn ${activePage === "admin" ? "active" : ""}`}
                onClick={() => setActivePage("admin")}
              >
                Admin
              </button>
            )}
          </div>
          <div className="nav-user">
            <span className="nav-username">{user.name}</span>
            <span className="nav-roll">{user.roll_no}</span>
            <button className="nav-logout" onClick={handleLogout}>
              Logout
            </button>
          </div>
        </nav>
      )}

      <main className="main-content">
        {activePage === "book" && (
          <SmartBooking user={user} onLogin={handleLogin} />
        )}
        {activePage === "mybookings" && user && (
          <MyBookings user={user} />
        )}
        {activePage === "admin" && user?.role === "admin" && (
          <AdminPanel user={user} />
        )}
      </main>
    </div>
  );
}
