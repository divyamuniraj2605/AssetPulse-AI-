import { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import api, { errorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { Alert, Badge, Empty, fmtDate, fmtMoney, Modal, Pager, Spinner } from "../components/ui";

const FAULTS = ["Bearing wear", "Overheating", "Lubrication", "Misalignment", "Electrical", "Seal leak", "Imbalance", "Other"];
const PRIORITIES = ["low", "medium", "high", "critical"];
const STATUSES = ["open", "in_progress", "completed", "cancelled"];
const today = () => new Date().toISOString().slice(0, 10);

export default function Maintenance() {
  const { user, can } = useAuth();
  const [sp] = useSearchParams();
  const [tab, setTab] = useState("list");
  const [data, setData] = useState(null);
  const [f, setF] = useState({ status: "", priority: "", q: "" });
  const [page, setPage] = useState(1);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const [modal, setModal] = useState(null);
  const [techs, setTechs] = useState([]);
  const [assets, setAssets] = useState([]);
  const [cal, setCal] = useState([]);

  const load = useCallback(() => {
    const params = { page, page_size: 10, ...Object.fromEntries(Object.entries(f).filter(([, v]) => v)) };
    api.get("/api/maintenance", { params }).then((r) => setData(r.data)).catch((e) => setErr(errorMessage(e)));
  }, [f, page]);
  useEffect(() => { const t = setTimeout(load, 200); return () => clearTimeout(t); }, [load]);

  useEffect(() => {
    if (can("admin", "manager")) {
      api.get("/api/users/technicians").then((r) => setTechs(r.data)).catch(() => {});
      api.get("/api/assets?page_size=100").then((r) => setAssets(r.data.items)).catch(() => {});
      if (sp.get("asset")) setModal({ mode: "create", task: { asset_id: sp.get("asset"), issue: "", fault_category: "", priority: "medium", assigned_technician: "", scheduled_date: today() } });
    }
  }, []); // eslint-disable-line

  useEffect(() => {
    if (tab === "calendar") api.get("/api/maintenance?page_size=200&status=open").then(async (a) => {
      const b = await api.get("/api/maintenance?page_size=200&status=in_progress"); setCal([...a.data.items, ...b.data.items]);
    }).catch((e) => setErr(errorMessage(e)));
  }, [tab, data]);

  const setFilter = (k) => (e) => { setF({ ...f, [k]: e.target.value }); setPage(1); };
  async function remove(t) {
    if (!window.confirm(`Delete task ${t.maintenance_id}?`)) return;
    try { await api.delete(`/api/maintenance/${t.maintenance_id}`); setMsg("Task deleted"); load(); } catch (e) { setErr(errorMessage(e)); }
  }
  const overdue = (t) => ["open", "in_progress"].includes(t.status) && t.scheduled_date.slice(0, 10) < today();

  return (
    <>
      <div className="page-head">
        <div><h1>Maintenance</h1><span className="muted">{user.role === "technician" ? "Tasks assigned to you" : "Requests, assignments, schedule and service history"}</span></div>
        {can("admin", "manager") && <button className="btn" onClick={() => setModal({ mode: "create", task: { asset_id: "", issue: "", fault_category: "", priority: "medium", assigned_technician: "", scheduled_date: today() } })}>+ New task</button>}
      </div>
      <Alert kind="err">{err}</Alert><Alert kind="ok">{msg}</Alert>
      <div className="tabs"><button className={tab === "list" ? "on" : ""} onClick={() => setTab("list")}>Tasks &amp; history</button><button className={tab === "calendar" ? "on" : ""} onClick={() => setTab("calendar")}>Schedule</button></div>

      {tab === "list" && (
        <div className="card">
          <div className="filters">
            <input placeholder="Search issue text…" value={f.q} onChange={setFilter("q")} aria-label="Search" style={{ flex: 2 }} />
            <select value={f.status} onChange={setFilter("status")} aria-label="Status"><option value="">All statuses</option>{STATUSES.map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}</select>
            <select value={f.priority} onChange={setFilter("priority")} aria-label="Priority"><option value="">All priorities</option>{PRIORITIES.map((s) => <option key={s}>{s}</option>)}</select>
          </div>
          {!data ? <Spinner /> : data.items.length === 0 ? <Empty>No maintenance tasks found.</Empty> : (
            <div className="table-wrap"><table><thead><tr><th>ID</th><th>Asset</th><th>Issue</th><th>Priority</th><th>Status</th><th>Scheduled</th><th>Technician</th><th>Cost</th><th></th></tr></thead><tbody>
              {data.items.map((t) => (
                <tr key={t.maintenance_id}><td className="mono small">{t.maintenance_id}</td><td><Link to={`/assets/${t.asset_id}`}>{t.asset_id}</Link></td><td style={{ maxWidth: 260 }}>{t.issue}</td>
                  <td><Badge value={t.priority} /></td><td><Badge value={t.status} />{overdue(t) && <span className="badge b-Critical" style={{ marginLeft: 4 }}>overdue</span>}</td>
                  <td>{fmtDate(t.scheduled_date)}</td><td>{t.technician_name || "–"}</td><td>{fmtMoney(t.cost)}</td>
                  <td className="right" style={{ whiteSpace: "nowrap" }}><button className="btn secondary sm" onClick={() => setModal({ mode: "edit", task: t })}>{user.role === "technician" ? "Update" : "Edit"}</button>{" "}
                    {can("admin", "manager") && <button className="btn danger sm" onClick={() => remove(t)}>Delete</button>}</td></tr>))}</tbody></table></div>)}
          {data && <Pager page={page} pageSize={10} total={data.total} onPage={setPage} />}
        </div>)}

      {tab === "calendar" && <Schedule tasks={cal} overdue={overdue} />}
      {modal && <TaskForm {...modal} techs={techs} assets={assets} role={user.role} onClose={() => setModal(null)} onSaved={(m) => { setModal(null); setMsg(m); load(); }} />}
    </>
  );
}

function Schedule({ tasks, overdue }) {
  const groups = {};
  [...tasks].sort((a, b) => a.scheduled_date.localeCompare(b.scheduled_date)).forEach((t) => { const m = t.scheduled_date.slice(0, 7); (groups[m] ||= []).push(t); });
  if (!tasks.length) return <div className="card"><Empty>No open or in-progress tasks are scheduled.</Empty></div>;
  return <div className="grid">{Object.entries(groups).map(([m, items]) => (
    <div className="card" key={m}><h2>{new Date(m + "-01").toLocaleString(undefined, { month: "long", year: "numeric" })}</h2>
      {items.map((t) => <div key={t.maintenance_id} className="row" style={{ padding: "8px 0", borderBottom: "1px solid #eef2f6" }}>
        <b style={{ width: 90 }}>{fmtDate(t.scheduled_date)}</b><Link to={`/assets/${t.asset_id}`} style={{ width: 80 }}>{t.asset_id}</Link><span style={{ flex: 1 }}>{t.issue}</span>
        <Badge value={t.priority} /><Badge value={t.status} />{overdue(t) && <span className="badge b-Critical">overdue</span>}<span className="muted small">{t.technician_name || "unassigned"}</span></div>)}</div>))}</div>;
}

function TaskForm({ mode, task, techs, assets, role, onClose, onSaved }) {
  const tech = role === "technician";
  const [v, setV] = useState({ ...task, scheduled_date: (task.scheduled_date || "").slice(0, 10), completion_date: (task.completion_date || "").slice(0, 10), cost: task.cost ?? "", downtime_hours: task.downtime_hours ?? "", action_taken: task.action_taken || "", assigned_technician: task.assigned_technician || "", fault_category: task.fault_category || "" });
  const [err, setErr] = useState("");
  const set = (k) => (e) => setV({ ...v, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault(); setErr("");
    try {
      if (mode === "create") {
        await api.post("/api/maintenance", { asset_id: v.asset_id, issue: v.issue, fault_category: v.fault_category || null, priority: v.priority, assigned_technician: v.assigned_technician || null, scheduled_date: v.scheduled_date });
        onSaved("Maintenance task created");
      } else {
        const body = { status: v.status, action_taken: v.action_taken || null, cost: v.cost === "" ? null : Number(v.cost), downtime_hours: v.downtime_hours === "" ? null : Number(v.downtime_hours), completion_date: v.completion_date || null };
        if (!tech) Object.assign(body, { issue: v.issue, fault_category: v.fault_category || null, priority: v.priority, assigned_technician: v.assigned_technician || null, scheduled_date: v.scheduled_date });
        await api.put(`/api/maintenance/${task.maintenance_id}`, Object.fromEntries(Object.entries(body).filter(([, x]) => x !== null)));
        onSaved("Task updated");
      }
    } catch (x) { setErr(errorMessage(x)); }
  }

  return (
    <Modal title={mode === "create" ? "New maintenance task" : `Task ${task.maintenance_id}`} onClose={onClose}>
      <form onSubmit={submit}><Alert kind="err">{err}</Alert>
        <div className="form-grid">
          <div className="field"><label htmlFor="ta">Asset *</label>{mode === "create" ? <select id="ta" required value={v.asset_id} onChange={set("asset_id")}><option value="">Select…</option>{assets.map((a) => <option key={a.asset_id} value={a.asset_id}>{a.asset_id} – {a.asset_name}</option>)}</select> : <input id="ta" disabled value={v.asset_id} />}</div>
          <div className="field"><label htmlFor="tp">Priority</label><select id="tp" disabled={tech} value={v.priority} onChange={set("priority")}>{PRIORITIES.map((p) => <option key={p}>{p}</option>)}</select></div>
        </div>
        <div className="field"><label htmlFor="ti">Issue / request *</label><textarea id="ti" rows={2} required minLength={3} disabled={tech} value={v.issue} onChange={set("issue")} /></div>
        <div className="form-grid">
          <div className="field"><label htmlFor="tf">Fault category</label><select id="tf" disabled={tech} value={v.fault_category} onChange={set("fault_category")}><option value="">–</option>{FAULTS.map((p) => <option key={p}>{p}</option>)}</select></div>
          <div className="field"><label htmlFor="tt">Assigned technician</label><select id="tt" disabled={tech} value={v.assigned_technician} onChange={set("assigned_technician")}><option value="">Unassigned</option>{techs.map((t) => <option key={t.user_id} value={t.user_id}>{t.name}</option>)}</select></div>
          <div className="field"><label htmlFor="td">Scheduled date *</label><input id="td" type="date" required disabled={tech} value={v.scheduled_date} onChange={set("scheduled_date")} /></div>
          {mode === "edit" && <div className="field"><label htmlFor="ts">Status</label><select id="ts" value={v.status} onChange={set("status")}>{STATUSES.map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}</select></div>}
        </div>
        {mode === "edit" && <>
          <div className="field"><label htmlFor="tw">Action taken (service record)</label><textarea id="tw" rows={2} value={v.action_taken} onChange={set("action_taken")} /></div>
          <div className="form-grid">
            <div className="field"><label htmlFor="tc">Cost</label><input id="tc" type="number" min="0" step="any" value={v.cost} onChange={set("cost")} /></div>
            <div className="field"><label htmlFor="th">Downtime (hours)</label><input id="th" type="number" min="0" step="any" value={v.downtime_hours} onChange={set("downtime_hours")} /></div>
            <div className="field"><label htmlFor="tx">Completion date</label><input id="tx" type="date" value={v.completion_date} onChange={set("completion_date")} /></div>
          </div></>}
        <div className="row" style={{ justifyContent: "flex-end" }}><button type="button" className="btn secondary" onClick={onClose}>Cancel</button><button className="btn">Save</button></div>
      </form>
    </Modal>
  );
}
