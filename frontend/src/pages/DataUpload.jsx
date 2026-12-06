import { useEffect, useState } from "react";
import api, { errorMessage } from "../api/client";
import { Alert, Empty, fmtDate, triggerDownload } from "../components/ui";

const TYPES = { readings: "Sensor readings", maintenance: "Maintenance records", assets: "Assets" };

export default function DataUpload() {
  const [type, setType] = useState("readings");
  const [file, setFile] = useState(null);
  const [create, setCreate] = useState(false);
  const [tpl, setTpl] = useState(null);
  const [res, setRes] = useState(null);
  const [hist, setHist] = useState([]);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const loadHist = () => api.get("/api/data/uploads").then((r) => setHist(r.data)).catch(() => {});
  useEffect(() => { loadHist(); }, []);
  useEffect(() => { api.get(`/api/data/template/${type}`).then((r) => setTpl(r.data)).catch(() => setTpl(null)); }, [type]);

  async function upload(e) {
    e.preventDefault(); if (!file) return;
    setErr(""); setRes(null); setBusy(true);
    const fd = new FormData(); fd.append("file", file); fd.append("dataset_type", type); fd.append("create_missing_assets", create);
    try { const { data } = await api.post("/api/data/upload", fd); setRes(data); loadHist(); } catch (x) { setErr(errorMessage(x)); }
    setBusy(false);
  }

  const etl = res?.etl;
  return (
    <>
      <div className="page-head"><div><h1>Data Upload &amp; ETL</h1><span className="muted">CSV / Excel → validate → clean → load to database → archive to S3 / storage</span></div></div>
      <div className="grid g2" style={{ marginBottom: 16 }}>
        <form className="card" onSubmit={upload}>
          <h2>1. Upload a file</h2><Alert kind="err">{err}</Alert>
          <div className="field"><label htmlFor="dt">Dataset type</label><select id="dt" value={type} onChange={(e) => { setType(e.target.value); setRes(null); }}>{Object.entries(TYPES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></div>
          <div className="field"><label htmlFor="f">File (.csv or .xlsx, max 10 MB)</label><input id="f" type="file" accept=".csv,.xlsx" onChange={(e) => setFile(e.target.files[0])} /></div>
          {type === "readings" && <label className="row" style={{ fontWeight: 400 }}><input type="checkbox" style={{ width: "auto" }} checked={create} onChange={(e) => setCreate(e.target.checked)} />Create placeholder assets for unknown asset IDs</label>}
          <button className="btn" disabled={!file || busy}>{busy ? "Processing…" : "Upload & run ETL"}</button>
        </form>
        <div className="card"><h2>Expected format</h2>
          {tpl && <><p className="small">Required columns: <span className="mono">{tpl.required_columns.join(", ")}</span></p><pre className="report-md mono small" style={{ maxHeight: 120 }}>{tpl.csv_template}</pre>
            <button className="btn secondary sm" onClick={() => triggerDownload(new Blob([tpl.csv_template], { type: "text/csv" }), `${type}_template.csv`)}>Download template</button></>}
          <p className="small muted" style={{ marginTop: 10 }}>Column names are case-insensitive. Use synthetic or anonymised data only — do not upload confidential records without authorisation.</p></div>
      </div>

      {res && (
        <div className="card" style={{ marginBottom: 16 }}>
          <h2>2. ETL report — {res.filename}</h2>
          <div className="grid g4">
            {[["Rows read", etl.rows_in], ["Rows loaded", etl.rows_out], ["Duplicates removed", etl.duplicates_removed], ["Invalid rows dropped", etl.invalid_rows_dropped], ["Out-of-range → missing", etl.out_of_range_values], ["Missing values filled", etl.missing_values_filled], ["Outliers flagged", etl.outliers_flagged], ["Time (s)", res.duration_seconds]]
              .map(([l, v]) => <div key={l} className="card stat" style={{ boxShadow: "none" }}><div className="label">{l}</div><div className="value" style={{ fontSize: "1.4rem" }}>{v}</div></div>)}
          </div>
          <h3 style={{ marginTop: 14 }}>Load result</h3>
          <dl className="kv">{Object.entries(res.load).map(([k, v]) => <><dt key={k}>{k.replace(/_/g, " ")}</dt><dd>{Array.isArray(v) ? (v.join(", ") || "–") : String(v)}</dd></>)}<dt>Processed file</dt><dd className="mono small">{res.processed_file}</dd></dl>
          {res.load.unknown_assets?.length > 0 && <Alert kind="warn">Rows for unknown asset(s) {res.load.unknown_assets.join(", ")} were skipped. Register those assets first (or tick “create placeholder assets”).</Alert>}
        </div>)}

      <div className="card"><h2>Upload history</h2>
        {hist.length === 0 ? <Empty>No uploads yet.</Empty> : <div className="table-wrap"><table><thead><tr><th>When</th><th>File</th><th>Type</th><th>Rows in → out</th><th>Duplicates</th><th>By</th></tr></thead><tbody>
          {hist.map((h) => <tr key={h.upload_id}><td>{fmtDate(h.created_at)}</td><td>{h.filename}</td><td>{h.dataset_type}</td><td>{h.etl.rows_in} → {h.etl.rows_out}</td><td>{h.etl.duplicates_removed}</td><td>{h.uploaded_by_name}</td></tr>)}</tbody></table></div>}</div>
    </>
  );
}
