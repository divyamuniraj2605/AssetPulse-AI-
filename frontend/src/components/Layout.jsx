import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { Badge } from "./ui";

const NAV = [
  { to: "/", label: "Dashboard", icon: "▦", end: true },
  { to: "/assets", label: "Assets", icon: "⚙" },
  { to: "/maintenance", label: "Maintenance", icon: "🛠" },
  { sec: "Intelligence" },
  { to: "/predictions", label: "ML Predictions", icon: "◎" },
  { to: "/assistant", label: "AI Assistant", icon: "✦" },
  { to: "/analytics", label: "Analytics", icon: "▤", roles: ["admin", "manager"] },
  { to: "/reports", label: "AI Reports", icon: "▧", roles: ["admin", "manager"] },
  { sec: "Data & admin", roles: ["admin", "manager"] },
  { to: "/data", label: "Data Upload / ETL", icon: "⇪", roles: ["admin", "manager"] },
  { to: "/users", label: "Users", icon: "☺", roles: ["admin"] },
];

export default function Layout() {
  const { user, logout, can } = useAuth();
  const nav = useNavigate();
  const [open, setOpen] = useState(false);
  const items = NAV.filter((n) => !n.roles || can(...n.roles));

  return (
    <div className="app">
      <div className="topbar"><button onClick={() => setOpen(!open)} aria-label="Menu">☰</button><b>AssetPulse AI</b></div>
      <aside className={`sidebar ${open ? "open" : ""}`} onClick={() => setOpen(false)}>
        <div className="brand">
          <span className="logo"><svg width="20" height="20" viewBox="0 0 32 32"><path d="M3 17h6l4-9 6 17 4-10h6" fill="none" stroke="#fff" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" /></svg></span>
          AssetPulse AI
        </div>
        <nav className="nav">
          {items.map((n, i) => n.sec ? <div key={i} className="sec">{n.sec}</div> :
            <NavLink key={n.to} to={n.to} end={n.end}><span aria-hidden>{n.icon}</span>{n.label}</NavLink>)}
        </nav>
        <div className="userbox">
          <b>{user.name}</b>
          <div style={{ margin: "4px 0 10px" }}><Badge value={user.role} /></div>
          <button className="btn secondary sm" onClick={() => { logout(); nav("/login"); }}>Sign out</button>
        </div>
      </aside>
      <main className="main"><Outlet /></main>
    </div>
  );
}
