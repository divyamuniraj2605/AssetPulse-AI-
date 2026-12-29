import { useCallback, useEffect, useState } from "react";
import api, { errorMessage } from "../api/client";
import ReportView from "../components/ReportView";
import { Alert, Empty, fmtDate, triggerDownload } from "../components/ui";

const TYPES = { monthly_maintenance: "Monthly maintenance summary", asset_health: "Asset health report", downtime_cost: "Downtime & cost report" };

export default function Reports() {
  const [type, setType] = useState("monthly_maintenance");
  const [month, setMonth] = useState("");
  const [list, setList] = useState([]);
  const [cur, setCur] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const load = useCallback(() => api.get("/api/reports").then((r) => setList(r.data)).catch((e) => setErr(errorMessage(e))), []);
  useEffect(() => { load(); }, [load]);

  async function generate() {
    setBusy(true); setErr("");
    try { const { data } = await api.post("/api/reports/generate", { report_type: type, month: type === "monthly_maintenance" && month ? month : null }); setCur(data); load(); } catch (e) { setErr(errorMessage(e)); }
    setBusy(false);
  }
  async function open(id) { try { const { data } = await api.get(`/api/reports/${id}`); setCur(data); } catch (e) { setErr(errorMessage(e)); } }
  async function download(r) {
    try { const res = await api.get(`/api/reports/${r.report_id}/download?format=pdf`, { responseType: "blob" }); triggerDownload(res.data, `${r.title}.pdf`); } catch (e) { setErr(errorMessage(e)); }
  }

  return (
    <>
      <div className="page-head"><div><h1>AI Reports</h1><span className="muted">Generated from actual stored maintenance and asset data</span></div></div>
      <Alert kind="err">{err}</Alert>
      <div className="grid g-main">
        <div className="card">
          <div className="row" style={{ marginBottom: 12 }}>
            <select style={{ width: 260 }} value={type} onChange={(e) => setType(e.target.value)} aria-label="Report type">{Object.entries(TYPES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
            {type === "monthly_maintenance" && <input style={{ width: 170 }} type="month" value={month} onChange={(e) => setMonth(e.target.value)} aria-label="Month" title="Leave empty for the latest month with data" />}
            <button className="btn" onClick={generate} disabled={busy}>{busy ? "Generating…" : "✦ Generate report"}</button>
          </div>
          {!cur ? <Empty>Choose a report type and click Generate.</Empty> : <>
            <div className="row" style={{ justifyContent: "space-between", marginBottom: 8 }}><b>{cur.title}</b><button className="btn secondary sm" onClick={() => download(cur)}>Download PDF</button></div>
            <ReportView md={cur.content_md} /></>}
        </div>
        <div className="card"><h2>Previous reports</h2>
          {list.length === 0 ? <Empty>None yet.</Empty> : list.map((r) => <div key={r.report_id} className="row" style={{ justifyContent: "space-between", padding: "8px 0", borderBottom: "1px solid #eef2f6" }}>
            <div><a href="#" onClick={(e) => { e.preventDefault(); open(r.report_id); }}>{r.title}</a><div className="small muted">{fmtDate(r.created_at)} · {r.created_by_name} · {r.engine}</div></div></div>)}</div>
      </div>
    </>
  );
}
