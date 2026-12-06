import { useCallback, useEffect, useState } from "react";
import api, { errorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { Alert, Badge, fmtDate, Modal, Spinner } from "../components/ui";

export default function Users() {
  const { user: me } = useAuth();
  const [users, setUsers] = useState(null);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const [modal, setModal] = useState(false);
  const load = useCallback(() => api.get("/api/users").then((r) => setUsers(r.data)).catch((e) => setErr(errorMessage(e))), []);
  useEffect(() => { load(); }, [load]);

  async function patch(u, body) {
    setErr(""); setMsg("");
    try { await api.put(`/api/users/${u.user_id}`, body); setMsg(`${u.name} updated`); load(); } catch (e) { setErr(errorMessage(e)); }
  }
  async function remove(u) {
    if (!window.confirm(`Delete user ${u.name}?`)) return;
    try { await api.delete(`/api/users/${u.user_id}`); setMsg("User deleted"); load(); } catch (e) { setErr(errorMessage(e)); }
  }

  return (
    <>
      <div className="page-head"><div><h1>User management</h1><span className="muted">Administrator only</span></div><button className="btn" onClick={() => setModal(true)}>+ Add user</button></div>
      <Alert kind="err">{err}</Alert><Alert kind="ok">{msg}</Alert>
      <div className="card">{!users ? <Spinner /> : <div className="table-wrap"><table><thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Account</th><th>Created</th><th></th></tr></thead><tbody>
        {users.map((u) => { const self = u.user_id === me.user_id; return (
          <tr key={u.user_id}><td><b>{u.name}</b>{self && <span className="muted small"> (you)</span>}</td><td>{u.email}</td>
            <td><select style={{ width: 140 }} value={u.role} disabled={self} onChange={(e) => patch(u, { role: e.target.value })} aria-label={`Role of ${u.name}`}>{["admin", "manager", "technician"].map((r) => <option key={r}>{r}</option>)}</select></td>
            <td><Badge value={u.is_active ? "active" : "inactive"}>{u.is_active ? "active" : "disabled"}</Badge></td><td>{fmtDate(u.created_at)}</td>
            <td className="right" style={{ whiteSpace: "nowrap" }}>{!self && <><button className="btn secondary sm" onClick={() => patch(u, { is_active: !u.is_active })}>{u.is_active ? "Disable" : "Enable"}</button>{" "}<button className="btn danger sm" onClick={() => remove(u)}>Delete</button></>}</td></tr>); })}</tbody></table></div>}</div>
      {modal && <NewUser onClose={() => setModal(false)} onSaved={() => { setModal(false); setMsg("User created"); load(); }} />}
    </>
  );
}

function NewUser({ onClose, onSaved }) {
  const [v, setV] = useState({ name: "", email: "", password: "", role: "technician" });
  const [err, setErr] = useState("");
  const set = (k) => (e) => setV({ ...v, [k]: e.target.value });
  async function submit(e) { e.preventDefault(); try { await api.post("/api/users", v); onSaved(); } catch (x) { setErr(errorMessage(x)); } }
  return (
    <Modal title="Add user" onClose={onClose}><form onSubmit={submit}><Alert kind="err">{err}</Alert>
      <div className="field"><label htmlFor="un">Name</label><input id="un" required minLength={2} value={v.name} onChange={set("name")} /></div>
      <div className="field"><label htmlFor="ue">Email</label><input id="ue" type="email" required value={v.email} onChange={set("email")} /></div>
      <div className="field"><label htmlFor="up">Initial password (min 8)</label><input id="up" type="password" required minLength={8} value={v.password} onChange={set("password")} autoComplete="new-password" /></div>
      <div className="field"><label htmlFor="ur">Role</label><select id="ur" value={v.role} onChange={set("role")}>{["admin", "manager", "technician"].map((r) => <option key={r}>{r}</option>)}</select></div>
      <div className="row" style={{ justifyContent: "flex-end" }}><button type="button" className="btn secondary" onClick={onClose}>Cancel</button><button className="btn">Create</button></div></form></Modal>
  );
}
