import { useEffect } from "react";

export const Badge = ({ value, children }) => <span className={`badge b-${value}`}>{children ?? String(value).replace("_", " ")}</span>;

export function StatCard({ label, value, sub, tone }) {
  return (
    <div className={`card stat ${tone || ""}`}>
      <div className="label">{label}</div>
      <div className="value">{value ?? "–"}</div>
      {sub && <div className="sub">{sub}</div>}
    </div>
  );
}

export const Spinner = () => <div className="center"><span className="spinner" aria-label="Loading" /></div>;
export const Alert = ({ kind = "info", children }) => children ? <div className={`alert ${kind}`} role="alert">{children}</div> : null;
export const Empty = ({ children }) => <div className="empty">{children}</div>;

export function Modal({ title, onClose, children }) {
  useEffect(() => {
    const h = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onClose]);
  return (
    <div className="overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title}>
        <div className="modal-head"><h2 style={{ margin: 0 }}>{title}</h2><button className="btn ghost" onClick={onClose} aria-label="Close">✕</button></div>
        {children}
      </div>
    </div>
  );
}

export function Pager({ page, pageSize, total, onPage }) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  return (
    <div className="pager">
      <span className="muted small">{total} record{total === 1 ? "" : "s"} · page {page} of {pages}</span>
      <div className="row">
        <button className="btn secondary sm" disabled={page <= 1} onClick={() => onPage(page - 1)}>Previous</button>
        <button className="btn secondary sm" disabled={page >= pages} onClick={() => onPage(page + 1)}>Next</button>
      </div>
    </div>
  );
}

export const fmtDate = (v) => (v ? String(v).slice(0, 10) : "–");
export const fmtMoney = (v) => (v == null || v === "" ? "–" : Number(v).toLocaleString(undefined, { maximumFractionDigits: 0 }));
export const COLORS = { Healthy: "#2e9e6b", Warning: "#d9951a", Critical: "#d64545", Unknown: "#8a98a6" };
export const PALETTE = ["#0f766e", "#2f6fd6", "#d9951a", "#8a4fd0", "#d64545", "#2e9e6b", "#5d6b7a", "#e07b39"];

export function triggerDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = filename; a.click();
  URL.revokeObjectURL(url);
}
