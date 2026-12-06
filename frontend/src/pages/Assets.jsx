import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { errorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { Alert, Badge, Empty, Modal, Pager, Spinner } from "../components/ui";

const EMPTY = { asset_id: "", asset_name: "", machine_type: "", manufacturer: "", location: "", installation_date: "", status: "active" };
const STATUSES = ["active", "inactive", "under_maintenance", "retired"];

export default function Assets() {
  const { can } = useAuth();
  const [data, setData] = useState(null);
  const [types, setTypes] = useState([]);
  const [f, setF] = useState({ q: "", status: "", condition: "", machine_type: "" });
  const [page, setPage] = useState(1);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const [modal, setModal] = useState(null); // null | {mode:'create'|'edit', asset}

  const load = useCallback(() => {
    const params = { page, page_size: 10, ...Object.fromEntries(Object.entries(f).filter(([, v]) => v)) };
    api.get("/api/assets", { params }).then((r) => setData(r.data)).catch((e) => setErr(errorMessage(e)));
  }, [f, page]);
  useEffect(() => { const t = setTimeout(load, 200); return () => clearTimeout(t); }, [load]);
  useEffect(() => { api.get("/api/assets/types").then((r) => setTypes(r.data)).catch(() => {}); }, [data?.total]);

  const setFilter = (k) => (e) => { setF({ ...f, [k]: e.target.value }); setPage(1); };

  async function remove(a) {
    if (!window.confirm(`Delete ${a.asset_id} and ALL its readings, predictions and maintenance records? This cannot be undone.`)) return;
    try { await api.delete(`/api/assets/${a.asset_id}`); setMsg(`${a.asset_id} deleted`); load(); } catch (e) { setErr(errorMessage(e)); }
  }

  return (
    <>
      <div className="page-head">
        <div><h1>Assets</h1><span className="muted">Register of machines and equipment</span></div>
        {can("admin", "manager") && <button className="btn" onClick={() => setModal({ mode: "create", asset: EMPTY })}>+ Register asset</button>}
      </div>
      <Alert kind="err">{err}</Alert><Alert kind="ok">{msg}</Alert>
      <div className="card">
        <div className="filters">
          <input placeholder="Search ID, name, location…" value={f.q} onChange={setFilter("q")} aria-label="Search" style={{ flex: 2 }} />
          <select value={f.machine_type} onChange={setFilter("machine_type")} aria-label="Type"><option value="">All types</option>{types.map((t) => <option key={t}>{t}</option>)}</select>
          <select value={f.condition} onChange={setFilter("condition")} aria-label="Condition"><option value="">All conditions</option>{["Healthy", "Warning", "Critical", "Unknown"].map((c) => <option key={c}>{c}</option>)}</select>
          <select value={f.status} onChange={setFilter("status")} aria-label="Status"><option value="">All statuses</option>{STATUSES.map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}</select>
        </div>
        {!data ? <Spinner /> : data.items.length === 0 ? <Empty>No assets match your filters.</Empty> : (
          <div className="table-wrap"><table>
            <thead><tr><th>ID</th><th>Name</th><th>Type</th><th>Location</th><th>Status</th><th>Condition</th><th>Est. life</th><th></th></tr></thead>
            <tbody>{data.items.map((a) => (
              <tr key={a.asset_id}>
                <td><Link to={`/assets/${a.asset_id}`}><b>{a.asset_id}</b></Link></td><td>{a.asset_name}</td><td>{a.machine_type}</td><td>{a.location || "–"}</td>
                <td><Badge value={a.status} /></td><td><Badge value={a.health?.condition || "Unknown"} /></td><td>{a.health?.rul_display || "–"}</td>
                <td className="right" style={{ whiteSpace: "nowrap" }}>
                  <Link className="btn secondary sm" to={`/assets/${a.asset_id}`}>Open</Link>{" "}
                  {can("admin", "manager") && <button className="btn secondary sm" onClick={() => setModal({ mode: "edit", asset: { ...EMPTY, ...a, installation_date: (a.installation_date || "").slice(0, 10) } })}>Edit</button>}{" "}
                  {can("admin") && <button className="btn danger sm" onClick={() => remove(a)}>Delete</button>}
                </td></tr>))}</tbody></table></div>)}
        {data && <Pager page={page} pageSize={10} total={data.total} onPage={setPage} />}
      </div>
      {modal && <AssetForm {...modal} onClose={() => setModal(null)} onSaved={(m) => { setModal(null); setMsg(m); load(); }} />}
    </>
  );
}

function AssetForm({ mode, asset, onClose, onSaved }) {
  const [v, setV] = useState(asset);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setV({ ...v, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault(); setErr(""); setBusy(true);
    const body = { ...v, installation_date: v.installation_date || null, manufacturer: v.manufacturer || null, location: v.location || null };
    try {
      if (mode === "create") { await api.post("/api/assets", body); onSaved(`Asset ${v.asset_id.toUpperCase()} registered`); }
      else {
        const { asset_id, ...rest } = body;
        await api.put(`/api/assets/${asset_id}`, { asset_name: rest.asset_name, machine_type: rest.machine_type, manufacturer: rest.manufacturer, location: rest.location, installation_date: rest.installation_date, status: rest.status });
        onSaved(`Asset ${asset_id} updated`);
      }
    } catch (e2) { setErr(errorMessage(e2)); setBusy(false); }
  }

  return (
    <Modal title={mode === "create" ? "Register asset" : `Edit ${asset.asset_id}`} onClose={onClose}>
      <form onSubmit={submit}>
        <Alert kind="err">{err}</Alert>
        <div className="form-grid">
          <div className="field"><label htmlFor="aid">Asset ID *</label><input id="aid" required disabled={mode === "edit"} pattern="[A-Za-z0-9_\-]+" minLength={2} value={v.asset_id} onChange={set("asset_id")} placeholder="e.g. AST-020" /></div>
          <div className="field"><label htmlFor="an">Name *</label><input id="an" required minLength={2} value={v.asset_name} onChange={set("asset_name")} /></div>
          <div className="field"><label htmlFor="mt">Machine type *</label><input id="mt" required list="mt-list" value={v.machine_type} onChange={set("machine_type")} /><datalist id="mt-list">{["Centrifugal Pump", "Electric Motor", "Air Compressor", "CNC Spindle", "Conveyor Drive", "Cooling Fan"].map((t) => <option key={t} value={t} />)}</datalist></div>
          <div className="field"><label htmlFor="mf">Manufacturer</label><input id="mf" value={v.manufacturer || ""} onChange={set("manufacturer")} /></div>
          <div className="field"><label htmlFor="lc">Location</label><input id="lc" value={v.location || ""} onChange={set("location")} /></div>
          <div className="field"><label htmlFor="id">Installation date</label><input id="id" type="date" value={v.installation_date || ""} onChange={set("installation_date")} /></div>
          <div className="field"><label htmlFor="st">Status</label><select id="st" value={v.status} onChange={set("status")}>{STATUSES.map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}</select></div>
        </div>
        <div className="row" style={{ justifyContent: "flex-end" }}><button type="button" className="btn secondary" onClick={onClose}>Cancel</button><button className="btn" disabled={busy}>{busy ? "Saving…" : "Save"}</button></div>
      </form>
    </Modal>
  );
}
