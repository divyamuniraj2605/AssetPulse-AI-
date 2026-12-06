import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, ComposedChart, Legend, Line, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import api, { errorMessage } from "../api/client";
import { Alert, PALETTE, Spinner } from "../components/ui";

export default function Analytics() {
  const [d, setD] = useState(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    Promise.all([api.get("/api/analytics/maintenance-by-month?months=12"), api.get("/api/analytics/fault-categories"), api.get("/api/analytics/downtime-by-asset"), api.get("/api/analytics/summary")])
      .then(([m, f, dt, s]) => setD({ months: m.data, faults: f.data, downtime: dt.data, s: s.data })).catch((e) => setErr(errorMessage(e)));
  }, []);
  if (err) return <Alert kind="err">{err}</Alert>;
  if (!d) return <Spinner />;
  return (
    <>
      <div className="page-head"><div><h1>Analytics</h1><span className="muted">Maintenance activity, downtime, cost and fault categories (completed work)</span></div></div>
      <div className="grid g2" style={{ marginBottom: 16 }}>
        <div className="card"><h2>Cost and downtime by month</h2><div style={{ height: 290 }}><ResponsiveContainer><ComposedChart data={d.months}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="month" fontSize={11} /><YAxis yAxisId="l" fontSize={11} /><YAxis yAxisId="r" orientation="right" fontSize={11} /><Tooltip /><Legend />
          <Bar isAnimationActive={false} yAxisId="l" dataKey="cost" name="Cost" fill="#2f6fd6" radius={[4, 4, 0, 0]} /><Line isAnimationActive={false} yAxisId="r" dataKey="downtime_hours" name="Downtime (h)" stroke="#d64545" strokeWidth={2} /></ComposedChart></ResponsiveContainer></div></div>
        <div className="card"><h2>Fault categories</h2><div style={{ height: 290 }}><ResponsiveContainer><PieChart><Pie isAnimationActive={false} data={d.faults} dataKey="count" nameKey="fault_category" outerRadius={95} label={({ fault_category, count }) => `${fault_category} (${count})`} labelLine={false} fontSize={11}>{d.faults.map((_, i) => <Cell key={i} fill={PALETTE[i % PALETTE.length]} />)}</Pie><Tooltip /></PieChart></ResponsiveContainer></div></div>
      </div>
      <div className="grid g2">
        <div className="card"><h2>Downtime by asset (top 10)</h2><div style={{ height: 320 }}><ResponsiveContainer><BarChart data={d.downtime} layout="vertical" margin={{ left: 20 }}><CartesianGrid horizontal={false} strokeDasharray="3 3" /><XAxis type="number" fontSize={11} /><YAxis type="category" dataKey="asset_id" fontSize={11} width={70} /><Tooltip /><Bar isAnimationActive={false} dataKey="downtime_hours" name="Downtime (h)" fill="#d9951a" radius={[0, 4, 4, 0]} /></BarChart></ResponsiveContainer></div></div>
        <div className="card"><h2>Cost by fault category</h2><div className="table-wrap"><table><thead><tr><th>Category</th><th>Tasks</th><th>Cost</th><th>Downtime (h)</th></tr></thead><tbody>
          {d.faults.map((f) => <tr key={f.fault_category}><td>{f.fault_category}</td><td>{f.count}</td><td>{f.cost.toLocaleString()}</td><td>{f.downtime_hours}</td></tr>)}</tbody></table></div></div>
      </div>
    </>
  );
}
