import { Badge } from "./ui";

const STATES = ["Healthy", "Warning", "Critical", "low", "medium", "high", "critical"];
const cells = (line) => line.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());

/** Shows a report: the small Markdown subset that the backend writes (headings, tables, bullets, notes). */
export default function ReportView({ md }) {
  const out = [];
  const lines = md.split("\n");
  for (let i = 0; i < lines.length; i++) {
    const ln = lines[i].trim();
    if (ln.startsWith("|")) {
      const rows = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) rows.push(cells(lines[i++]));
      i--;
      const [head, , ...body] = rows;
      out.push(<div className="table-wrap" key={i} style={{ marginBottom: 14 }}><table>
        <thead><tr>{head.map((h) => <th key={h}>{h}</th>)}</tr></thead>
        <tbody>{body.map((r, n) => <tr key={n}>{r.map((c, k) => <td key={k}>{STATES.includes(c) ? <Badge value={c} /> : c}</td>)}</tr>)}</tbody></table></div>);
    } else if (ln.startsWith("### ")) out.push(<h4 key={i} style={{ margin: "12px 0 6px" }}>{ln.slice(4)}</h4>);
    else if (ln.startsWith("## ")) out.push(<h3 key={i} style={{ margin: "18px 0 8px" }}>{ln.slice(3)}</h3>);
    else if (ln.startsWith("# ") || !ln) continue;
    else if (ln === "---") out.push(<hr key={i} style={{ border: 0, borderTop: "1px solid #dfe6ec", margin: "14px 0" }} />);
    else if (/^[-*] /.test(ln)) out.push(<div key={i} style={{ paddingLeft: 14, margin: "4px 0" }}>• {ln.slice(2)}</div>);
    else if (/^_.+_$/.test(ln)) out.push(<p key={i} className="small muted">{ln.slice(1, -1)}</p>);
    else out.push(<p key={i} style={{ lineHeight: 1.6 }}>{ln}</p>);
  }
  return <div>{out}</div>;
}
