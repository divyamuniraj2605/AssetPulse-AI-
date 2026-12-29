import { useState } from "react";
import { useNavigate } from "react-router-dom";
import api, { errorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { Alert } from "../components/ui";

// Build with VITE_SHOW_DEMO_LOGINS=false for a public site: the list (and its passwords) is left out of the bundle.
const DEMO = import.meta.env.VITE_SHOW_DEMO_LOGINS === "false" ? [] : [
  ["Administrator", "admin@assetpulse.local", "Admin@123"],
  ["Maintenance manager", "manager@assetpulse.local", "Manager@123"],
  ["Technician", "tech1@assetpulse.local", "Tech@1234"],
];

export default function Login() {
  const { login } = useAuth();
  const nav = useNavigate();
  const [mode, setMode] = useState("login");
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setError(""); setInfo(""); setBusy(true);
    try {
      if (mode === "register") {
        await api.post("/api/auth/register", form);
        setInfo("Account created as a technician. You can sign in now.");
        setMode("login");
      } else {
        await login(form.email, form.password);
        nav("/");
      }
    } catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  }

  return (
    <div className="login-wrap">
      <section className="login-hero">
        <h1>AssetPulse AI</h1>
        <p style={{ fontSize: "1.1rem", maxWidth: 480 }}>Intelligent predictive maintenance &amp; asset management — monitor equipment health, estimate remaining life and plan maintenance before failures happen.</p>
        <ul>
          <li>Machine-learning condition classification &amp; remaining-useful-life estimates</li>
          <li>CSV upload with a validated Pandas ETL pipeline</li>
          <li>AI assistant, report and recommendation generators grounded in your data</li>
        </ul>
        <p className="small" style={{ opacity: .75 }}>Decision-support only. Predictions are estimates trained on synthetic demonstration data and must be reviewed by qualified maintenance personnel.</p>
      </section>
      <section className="login-form">
        <form className="card login-card" onSubmit={submit}>
          <h2>{mode === "login" ? "Sign in" : "Create account"}</h2>
          <Alert kind="err">{error}</Alert>
          <Alert kind="ok">{info}</Alert>
          {mode === "register" && <div className="field"><label htmlFor="name">Full name</label><input id="name" required minLength={2} value={form.name} onChange={set("name")} /></div>}
          <div className="field"><label htmlFor="email">Email</label><input id="email" type="email" required autoComplete="username" value={form.email} onChange={set("email")} /></div>
          <div className="field"><label htmlFor="pw">Password</label><input id="pw" type="password" required minLength={mode === "register" ? 8 : 1} autoComplete={mode === "login" ? "current-password" : "new-password"} value={form.password} onChange={set("password")} /></div>
          <button className="btn" style={{ width: "100%", justifyContent: "center" }} disabled={busy}>{busy ? "Please wait…" : mode === "login" ? "Sign in" : "Register"}</button>
          <p className="small muted" style={{ textAlign: "center" }}>
            {mode === "login" ? <>No account? <a href="#" onClick={(e) => { e.preventDefault(); setMode("register"); setError(""); }}>Register</a></> : <>Have an account? <a href="#" onClick={(e) => { e.preventDefault(); setMode("login"); setError(""); }}>Sign in</a></>}
          </p>
          {mode === "login" && DEMO.length > 0 && (
            <div className="demo-box"><b>Demo accounts</b> (click to fill)
              {DEMO.map(([r, e, p]) => <button type="button" key={e} onClick={() => setForm({ ...form, email: e, password: p })}>{r}: {e}</button>)}
            </div>
          )}
        </form>
      </section>
    </div>
  );
}
