import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import api, { errorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { Alert, Badge, Empty, fmtDate, Modal, Spinner } from "../components/ui";

const SENSORS = [["temperature", "Temperature (°C)", "#d64545"], ["vibration", "Vibration (mm/s)", "#2f6fd6"], ["pressure", "Pressure", "#0f766e"], ["current", "Current (A)", "#8a4fd0"], ["rotational_speed", "Speed (rpm)", "#e07b39"]];

export default function AssetDetail() {
  const { id } = useParams();
  const { can } = useAuth();
  const [a, setA] = useState(null);
  const [readings, setReadings] = useState([]);
  const [history, setHistory] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [sensor, setSensor] = useState("temperature");
  const [pred, setPred] = useState(null);
  const [rec, setRec] = useState(null);
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");
  const [showReading, setShowReading] = useState(false);

  const load = useCallback(async () => {
    try {
      const [x, r, h, t] = await Promise.all([api.get(`/api/assets/${id}`), api.get(`/api/assets/${id}/readings?limit=120`), api.get(`/api/assets/${id}/predictions?limit=10`), api.get(`/api/maintenance?asset_id=${id}&page_size=50`)]);
      setA(x.data); setReadings(r.data); setHistory(h.data); setTasks(t.data.items);
    } catch (e) { setErr(errorMessage(e)); }
  }, [id]);
  useEffect(() => { load(); }, [load]);

  async function predict() {
    setBusy("predict"); setErr("");
    try { const { data } = await api.post(`/api/ml/predict/asset/${id}`); setPred(data); await load(); } catch (e) { setErr(errorMessage(e)); }
    setBusy("");
  }
  async function recommend() {
    setBusy("rec"); setErr("");
    try { const { data } = await api.post(`/api/ai/recommendation/${id}`); setRec(data); await load(); } catch (e) { setErr(errorMessage(e)); }
    setBusy("");
  }

  if (!a) return err ? <Alert kind="err">{err} <Link to="/assets">Back to assets</Link></Alert> : <Spinner />;
  const h = a.health;
  const meta = SENSORS.find((s) => s[0] === sensor);
  const chart = readings.map((r) => ({ ...r, day: String(r.timestamp).slice(5, 10) }));

  return (
    <>
      <div className="page-head">
        <div><Link to="/assets" className="small">← Assets</Link><h1>{a.asset_name} <span className="muted" style={{ fontWeight: 400 }}>{a.asset_id}</span></h1></div>
        <div className="row">
          <button className="btn secondary" onClick={() => setShowReading(true)}>+ Add reading</button>
          <button className="btn" onClick={predict} disabled={!!busy}>{busy === "predict" ? "Predicting…" : "Run ML prediction"}</button>
          <button className="btn" onClick={recommend} disabled={!!busy}>{busy === "rec" ? "Generating…" : "✦ AI recommendation"}</button>
        </div>
      </div>
      <Alert kind="err">{err}</Alert>

      <div className="grid g3" style={{ marginBottom: 16 }}>
        <div className="card"><h2>Profile</h2><dl className="kv">
          <dt>Type</dt><dd>{a.machine_type}</dd><dt>Manufacturer</dt><dd>{a.manufacturer || "–"}</dd><dt>Location</dt><dd>{a.location || "–"}</dd>
          <dt>Installed</dt><dd>{fmtDate(a.installation_date)}</dd><dt>Status</dt><dd><Badge value={a.status} /></dd><dt>Readings stored</dt><dd>{a.reading_count}</dd><dt>Open tasks</dt><dd>{a.open_tasks}</dd></dl></div>
        <div className="card"><h2>Predicted condition</h2>
          {h ? <>
            <div style={{ fontSize: "1.8rem", fontWeight: 700 }}><Badge value={h.condition}>{h.condition}</Badge></div>
            <dl className="kv" style={{ marginTop: 10 }}><dt>Est. remaining life</dt><dd>{h.rul_display}</dd><dt>Confidence</dt><dd>{Math.round(h.confidence * 100)}%</dd><dt>Operating pattern</dt><dd>{h.cluster}</dd><dt>Predicted at</dt><dd>{fmtDate(h.predicted_at)}</dd></dl>
          </> : <p className="muted">No prediction yet. Click “Run ML prediction”.</p>}
          <div className="disclaimer">Model estimate on synthetic data. Warning/Critical is not proof of failure.</div></div>
        <div className="card"><h2>Latest reading</h2>
          {a.latest_reading ? <dl className="kv"><dt>Time</dt><dd>{String(a.latest_reading.timestamp).replace("T", " ").slice(0, 16)}</dd>
            {SENSORS.map(([k, label]) => <><dt key={k + "l"}>{label.split(" (")[0]}</dt><dd key={k}>{a.latest_reading[k]}</dd></>)}<dt>Op. hours</dt><dd>{a.latest_reading.operating_hours}</dd></dl>
            : <p className="muted">No readings yet — add one or upload a CSV.</p>}</div>
      </div>

      {pred && (
        <div className="card" style={{ marginBottom: 16 }}>
          <h2>Latest prediction details</h2>
          <div className="grid g3">
            <div><b>Class probabilities</b>{Object.entries(pred.probabilities).map(([k, v]) => <div key={k} style={{ margin: "6px 0" }}><div className="row small" style={{ justifyContent: "space-between" }}><span>{k}</span><span>{(v * 100).toFixed(1)}%</span></div><div className="bar"><i style={{ width: `${v * 100}%` }} /></div></div>)}</div>
            <div><b>Models</b><p className="small">Regression: {pred.model_info.regression_model}<br />Classification: {pred.model_info.classification_model}<br />Clustering: {pred.model_info.clustering}<br />Used the mean of the last {pred.readings_used} reading(s).</p>
              {!pred.models_agree && <Alert kind="warn">The classifier and the RUL estimate disagree ({pred.condition} vs {pred.rul_based_condition}). Treat this result with extra caution.</Alert>}</div>
            <div><b>Limitations</b><ul className="small" style={{ paddingLeft: 18 }}>{pred.limitations.map((l) => <li key={l}>{l}</li>)}</ul></div>
          </div>
        </div>)}

      {rec && (
        <div className="card" style={{ marginBottom: 16, borderLeft: "4px solid var(--brand)" }}>
          <h2>✦ AI recommendation <span className="muted small">({rec.engine})</span></h2>
          {rec.observations.length > 0 && <><b>Observations</b><ul>{rec.observations.map((o) => <li key={o}>{o}</li>)}</ul></>}
          <b>Suggested next steps</b><div style={{ whiteSpace: "pre-wrap", margin: "6px 0" }}>{rec.text}</div>
          <Alert kind="warn">{rec.disclaimer}</Alert>
        </div>)}

      <div className="card" style={{ marginBottom: 16 }}>
        <div className="row" style={{ justifyContent: "space-between" }}><h2>Sensor history</h2>
          <select style={{ width: 200 }} value={sensor} onChange={(e) => setSensor(e.target.value)} aria-label="Sensor">{SENSORS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></div>
        {chart.length === 0 ? <Empty>No readings to chart.</Empty> : (
          <div style={{ height: 280 }}><ResponsiveContainer><LineChart data={chart}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="day" fontSize={11} minTickGap={24} /><YAxis fontSize={11} domain={["auto", "auto"]} /><Tooltip /><Legend />
            <Line isAnimationActive={false} type="monotone" dataKey={sensor} name={meta[1]} stroke={meta[2]} dot={false} strokeWidth={2} /></LineChart></ResponsiveContainer></div>)}
      </div>

      <div className="grid g2">
        <div className="card"><h2>Maintenance history</h2>
          {tasks.length === 0 ? <Empty>No maintenance records.</Empty> : <div className="table-wrap"><table><thead><tr><th>Scheduled</th><th>Issue</th><th>Priority</th><th>Status</th></tr></thead><tbody>
            {tasks.slice(0, 8).map((t) => <tr key={t.maintenance_id}><td>{fmtDate(t.scheduled_date)}</td><td>{t.issue.slice(0, 55)}</td><td><Badge value={t.priority} /></td><td><Badge value={t.status} /></td></tr>)}</tbody></table></div>}
          {can("admin", "manager") && <p><Link to={`/maintenance?asset=${a.asset_id}`}>Create a task for this asset →</Link></p>}</div>
        <div className="card"><h2>Prediction history</h2>
          {history.length === 0 ? <Empty>No predictions stored yet.</Empty> : <div className="table-wrap"><table><thead><tr><th>When</th><th>Condition</th><th>Est. RUL</th></tr></thead><tbody>
            {history.map((p, i) => <tr key={i}><td>{String(p.predicted_at).replace("T", " ").slice(0, 16)}</td><td><Badge value={p.condition} /></td><td>{p.rul_days} d</td></tr>)}</tbody></table></div>}</div>
      </div>
      {showReading && <ReadingForm id={id} onClose={() => setShowReading(false)} onSaved={() => { setShowReading(false); load(); }} />}
    </>
  );
}

function ReadingForm({ id, onClose, onSaved }) {
  const [v, setV] = useState({ temperature: "", vibration: "", pressure: "", rotational_speed: "", current: "", operating_hours: "" });
  const [err, setErr] = useState("");
  const set = (k) => (e) => setV({ ...v, [k]: e.target.value });
  async function submit(e) {
    e.preventDefault(); setErr("");
    try { await api.post(`/api/assets/${id}/readings`, Object.fromEntries(Object.entries(v).map(([k, x]) => [k, Number(x)]))); onSaved(); } catch (x) { setErr(errorMessage(x)); }
  }
  return (
    <Modal title={`Add reading for ${id}`} onClose={onClose}>
      <form onSubmit={submit}><Alert kind="err">{err}</Alert>
        <div className="form-grid">{[["temperature", "Temperature (°C)"], ["vibration", "Vibration (mm/s)"], ["pressure", "Pressure"], ["rotational_speed", "Rotational speed (rpm)"], ["current", "Current (A)"], ["operating_hours", "Operating hours"]].map(([k, l]) =>
          <div className="field" key={k}><label htmlFor={k}>{l}</label><input id={k} type="number" step="any" required value={v[k]} onChange={set(k)} /></div>)}</div>
        <p className="small muted">The reading is stored with the current time.</p>
        <div className="row" style={{ justifyContent: "flex-end" }}><button type="button" className="btn secondary" onClick={onClose}>Cancel</button><button className="btn">Save reading</button></div>
      </form>
    </Modal>
  );
}
