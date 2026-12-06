import { useEffect, useRef, useState } from "react";
import api, { errorMessage } from "../api/client";
import { Alert } from "../components/ui";

function DataTable({ rows }) {
  if (!rows?.length || typeof rows[0] !== "object") return null;
  const flat = rows.filter((r) => !r.asset && !r.by_fault_category && !("condition_distribution" in r));
  if (!flat.length) return null;
  const cols = Object.keys(flat[0]).filter((c) => typeof flat[0][c] !== "object").slice(0, 7);
  return (
    <details style={{ marginTop: 8 }}><summary className="small">Data used for this answer ({flat.length} record{flat.length === 1 ? "" : "s"})</summary>
      <div className="table-wrap"><table className="small"><thead><tr>{cols.map((c) => <th key={c}>{c.replace(/_/g, " ")}</th>)}</tr></thead><tbody>
        {flat.slice(0, 15).map((r, i) => <tr key={i}>{cols.map((c) => <td key={c}>{String(r[c] ?? "–")}</td>)}</tr>)}</tbody></table></div></details>
  );
}

export default function Assistant() {
  const [log, setLog] = useState([{ role: "bot", text: "Hi! I answer questions using the assets, predictions and maintenance records stored in AssetPulse. I never invent values — if the records don't contain the answer I'll say so." }]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [sug, setSug] = useState([]);
  const [status, setStatus] = useState(null);
  const [err, setErr] = useState("");
  const end = useRef(null);

  useEffect(() => { api.get("/api/ai/status").then((r) => { setSug(r.data.suggestions); setStatus(r.data); }).catch(() => {}); }, []);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [log, busy]);

  async function ask(q) {
    const text = (q ?? input).trim();
    if (text.length < 2 || busy) return;
    setInput(""); setErr(""); setBusy(true);
    setLog((l) => [...l, { role: "user", text }]);
    try {
      const { data } = await api.post("/api/ai/chat", { message: text });
      setLog((l) => [...l, { role: "bot", text: data.answer, data: data.data, meta: data }]);
      if (data.suggestions) setSug(data.suggestions);
    } catch (e) { setErr(errorMessage(e)); }
    setBusy(false);
  }

  return (
    <>
      <div className="page-head"><div><h1>AI Maintenance Assistant</h1><span className="muted">Ask in plain English — answers come from your stored records</span></div>
        {status && <span className="badge b-Unknown">{status.engine}</span>}</div>
      <Alert kind="err">{err}</Alert>
      <div className="card chat">
        <div className="chat-log" aria-live="polite">
          {log.map((m, i) => (
            <div key={i} className={`msg ${m.role}`}>{m.text}
              {m.role === "bot" && m.meta?.tool && <div className="small muted" style={{ marginTop: 6 }}>Source: tool <span className="mono">{m.meta.tool}</span> · {m.meta.record_count} record(s) · {m.meta.engine}</div>}
              {m.data && <DataTable rows={m.data} />}
              {m.meta?.disclaimer && <div className="disclaimer">{m.meta.disclaimer}</div>}
            </div>))}
          {busy && <div className="msg bot"><span className="spinner" /></div>}
          <div ref={end} />
        </div>
        <div className="chips">{sug.map((s) => <button key={s} className="chip" onClick={() => ask(s)} disabled={busy}>{s}</button>)}</div>
        <form className="row" onSubmit={(e) => { e.preventDefault(); ask(); }}>
          <input style={{ flex: 1 }} value={input} onChange={(e) => setInput(e.target.value)} placeholder="e.g. Which machines have a critical status?" maxLength={500} aria-label="Your question" />
          <button className="btn" disabled={busy || input.trim().length < 2}>Ask</button>
        </form>
      </div>
    </>
  );
}
