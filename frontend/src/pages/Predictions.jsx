import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import api, { errorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { Alert, Badge, Spinner } from "../components/ui";

const FIELDS = [
  ["temperature", "Temperature (°C)", 62, "-50 to 300"], ["vibration", "Vibration (mm/s)", 2.0, "0 to 50"], ["pressure", "Pressure", 84, "0 to 1000"],
  ["rotational_speed", "Rotational speed (rpm)", 2900, "0 to 20000"], ["current", "Current (A)", 14, "0 to 1000"], ["operating_hours", "Operating hours since overhaul", 300, "≥ 0"],
];
const PRESETS = { "Healthy-looking": [62, 2.0, 84, 2900, 14, 300], "Worn-looking": [75, 5.5, 75, 2820, 19, 3800], "Severely worn": [84, 7.0, 71, 2790, 21, 4800] };

export default function Predictions() {
  const { can } = useAuth();
  const [meta, setMeta] = useState(null);
  const [v, setV] = useState(Object.fromEntries(FIELDS.map(([k, , d]) => [k, d])));
  const [res, setRes] = useState(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");

  useEffect(() => { api.get("/api/ml/models").then((r) => setMeta(r.data)).catch((e) => setErr(errorMessage(e))); }, []);

  async function run(e) {
    e.preventDefault(); setErr(""); setBusy(true);
    try { const { data } = await api.post("/api/ml/predict", Object.fromEntries(Object.entries(v).map(([k, x]) => [k, Number(x)]))); setRes(data); } catch (x) { setErr(errorMessage(x)); }
    setBusy(false);
  }
  async function refreshAll() {
    setBusy(true); setMsg(""); setErr("");
    try { const { data } = await api.post("/api/ml/predict/all"); setMsg(`Predictions refreshed for ${data.predicted} asset(s).${data.skipped_no_readings.length ? ` Skipped (no readings): ${data.skipped_no_readings.join(", ")}` : ""}`); } catch (x) { setErr(errorMessage(x)); }
    setBusy(false);
  }
  const preset = (arr) => setV(Object.fromEntries(FIELDS.map(([k], i) => [k, arr[i]])));

  return (
    <>
      <div className="page-head"><div><h1>ML Predictions</h1><span className="muted">What-if prediction, model evaluation and limitations</span></div>
        {can("admin", "manager") && <button className="btn secondary" onClick={refreshAll} disabled={busy}>Re-run predictions for all assets</button>}</div>
      <Alert kind="err">{err}</Alert><Alert kind="ok">{msg}</Alert>
      <div className="grid g2" style={{ marginBottom: 16 }}>
        <form className="card" onSubmit={run}>
          <h2>Enter sensor values</h2>
          <div className="row" style={{ marginBottom: 12 }}>{Object.entries(PRESETS).map(([n, a]) => <button type="button" key={n} className="chip" onClick={() => preset(a)}>{n}</button>)}</div>
          <div className="form-grid">{FIELDS.map(([k, l, , r]) => <div className="field" key={k}><label htmlFor={k}>{l}</label><input id={k} type="number" step="any" required value={v[k]} onChange={(e) => setV({ ...v, [k]: e.target.value })} /><span className="small muted">{r}</span></div>)}</div>
          <button className="btn" disabled={busy}>{busy ? "Predicting…" : "Predict"}</button>
          <p className="small muted">Nothing is stored for what-if predictions. To save a prediction for a machine, use “Run ML prediction” on its asset page.</p>
        </form>
        <div className="card">
          <h2>Result</h2>
          {!res ? <p className="muted">Enter values and click Predict.</p> : <>
            <div className="row" style={{ gap: 18 }}>
              <div><div className="muted small">Condition (classification)</div><div style={{ fontSize: "1.7rem", fontWeight: 700 }}><Badge value={res.condition}>{res.condition}</Badge></div><div className="small muted">confidence {(res.confidence * 100).toFixed(0)}%</div></div>
              <div><div className="muted small">Est. remaining useful life (regression)</div><div style={{ fontSize: "1.7rem", fontWeight: 700 }}>{res.rul_display}</div></div>
              <div><div className="muted small">Operating pattern (K-Means)</div><div style={{ fontWeight: 700, marginTop: 6 }}>{res.cluster.label}</div></div>
            </div>
            <div style={{ height: 170, marginTop: 12 }}><ResponsiveContainer><BarChart data={Object.entries(res.probabilities).map(([name, p]) => ({ name, p: +(p * 100).toFixed(1) }))} layout="vertical"><CartesianGrid horizontal={false} strokeDasharray="3 3" /><XAxis type="number" domain={[0, 100]} unit="%" fontSize={11} /><YAxis type="category" dataKey="name" fontSize={12} width={64} /><Tooltip /><Bar isAnimationActive={false} dataKey="p" name="Probability %" fill="#0f766e" radius={[0, 4, 4, 0]} /></BarChart></ResponsiveContainer></div>
            {!res.models_agree && <Alert kind="warn">The classifier ({res.condition}) and the RUL estimate ({res.rul_based_condition}) disagree — borderline case.</Alert>}
            <details><summary className="small">Input values used</summary><pre className="small mono">{JSON.stringify(res.inputs, null, 1)}</pre></details>
          </>}
          <div className="disclaimer">Prototype trained on synthetic data. Advisory only — review by qualified maintenance personnel is required.</div>
        </div>
      </div>
      {!meta ? <Spinner /> : <ModelPanel m={meta} />}
    </>
  );
}

function ModelPanel({ m }) {
  const r = m.regression, c = m.classification, k = m.clustering;
  const imp = Object.entries(m.feature_importance.regression || {}).map(([name, v]) => ({ name, v: +v.toFixed(3) }));
  return (
    <div className="grid">
      <div className="card"><h2>Model evaluation (held-out test machines)</h2>
        <p className="small muted">{m.split.method}. Train: {m.split.train_machines} machines / {m.split.train_rows.toLocaleString()} rows · Test: {m.split.test_machines} machines / {m.split.test_rows.toLocaleString()} rows. Data are synthetic. Model version {m.version}.</p>
        <div className="grid g2">
          <div><h3>Regression — {r.target}</h3><div className="table-wrap"><table><thead><tr><th>Model</th><th>CV RMSE</th><th>MAE</th><th>RMSE</th><th>R²</th></tr></thead><tbody>
            {r.models.map((x) => <tr key={x.model} style={x.model === r.selected ? { background: "var(--brand-l)" } : {}}><td>{x.model}{x.model === r.selected && " ✓"}</td><td>{x.cv_rmse}</td><td>{x.test.MAE}</td><td>{x.test.RMSE}</td><td>{x.test.R2}</td></tr>)}
            <tr className="muted"><td>Baseline (predict mean)</td><td>–</td><td>{r.baseline_mean_predictor_test.MAE}</td><td>{r.baseline_mean_predictor_test.RMSE}</td><td>{r.baseline_mean_predictor_test.R2}</td></tr></tbody></table></div>
            <p className="small muted">Selected by lowest cross-validated RMSE; test metrics are on unseen machines.</p></div>
          <div><h3>Classification — Healthy / Warning / Critical</h3><div className="table-wrap"><table><thead><tr><th>Model</th><th>CV F1</th><th>Acc.</th><th>Prec.</th><th>Recall</th><th>F1</th></tr></thead><tbody>
            {c.models.map((x) => <tr key={x.model} style={x.model === c.selected ? { background: "var(--brand-l)" } : {}}><td>{x.model}{x.model === c.selected && " ✓"}</td><td>{x.cv_f1_macro}</td><td>{x.test.accuracy}</td><td>{x.test.precision_macro}</td><td>{x.test.recall_macro}</td><td>{x.test.f1_macro}</td></tr>)}</tbody></table></div>
            <p className="small muted">Precision/recall/F1 are macro-averaged over the three classes.</p></div>
        </div>
        <div className="grid g2" style={{ marginTop: 12 }}>
          <div><h3>Confusion matrix ({c.selected})</h3><div className="table-wrap"><table><thead><tr><th>Actual ↓ / Predicted →</th>{c.labels.map((l) => <th key={l}>{l}</th>)}</tr></thead><tbody>
            {c.confusion_matrix.map((row, i) => <tr key={i}><td><b>{c.labels[i]}</b></td>{row.map((x, j) => <td key={j} style={{ background: i === j ? "#dff3e9" : x ? "#fbe0e0" : undefined }}>{x}</td>)}</tr>)}</tbody></table></div></div>
          <div><h3>Feature importance <span className="muted small">(RUL regression model)</span></h3><div style={{ height: 190 }}><ResponsiveContainer><BarChart data={imp} layout="vertical"><XAxis type="number" fontSize={11} /><YAxis type="category" dataKey="name" fontSize={11} width={110} /><Tooltip /><Bar isAnimationActive={false} dataKey="v" fill="#2f6fd6" radius={[0, 4, 4, 0]} /></BarChart></ResponsiveContainer></div></div>
        </div>
      </div>
      <div className="card"><h2>Clustering — K-Means (k={k.k}, silhouette {k.silhouette_k3})</h2>
        <div className="table-wrap"><table><thead><tr><th>Interpreted pattern</th><th>Size</th><th>Temp</th><th>Vibration</th><th>Pressure</th><th>Speed</th><th>Current</th><th>Healthy / Warning / Critical records</th></tr></thead><tbody>
          {[...k.clusters].sort((a, b) => a.centroid.vibration - b.centroid.vibration).map((x) => <tr key={x.cluster_id}><td><b>{x.label}</b></td><td>{x.size}</td><td>{x.centroid.temperature}</td><td>{x.centroid.vibration}</td><td>{x.centroid.pressure}</td><td>{x.centroid.rotational_speed}</td><td>{x.centroid.current}</td><td>{x.condition_mix.Healthy} / {x.condition_mix.Warning} / {x.condition_mix.Critical}</td></tr>)}</tbody></table></div>
        <p className="small muted">{k.note} Silhouette by k: {Object.entries(k.silhouette_by_k).map(([a, b]) => `k=${a}: ${b}`).join(" · ")}.</p></div>
      <Alert kind="warn"><b>Limitations.</b><ul style={{ margin: "4px 0 0", paddingLeft: 18 }}>{m.limitations.map((l) => <li key={l}>{l}</li>)}</ul></Alert>
    </div>
  );
}
