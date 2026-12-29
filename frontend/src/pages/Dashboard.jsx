import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import api, { errorMessage } from "../api/client";
import { Alert, Badge, COLORS, fmtMoney, Spinner, StatCard } from "../components/ui";

export default function Dashboard() {
  const [s, setS] = useState(null);
  const [months, setMonths] = useState([]);
  const [trend, setTrend] = useState([]);
  const [err, setErr] = useState("");

  useEffect(() => {
    Promise.all([api.get("/api/analytics/summary"), api.get("/api/analytics/maintenance-by-month?months=8"), api.get("/api/analytics/fleet-trend?days=30")])
      .then(([a, b, c]) => { setS(a.data); setMonths(b.data); setTrend(c.data); })
      .catch((e) => setErr(errorMessage(e)));
  }, []);

  if (err) return <Alert kind="err">{err}</Alert>;
  if (!s) return <Spinner />;
  const dist = Object.entries(s.condition_distribution).filter(([, v]) => v > 0).map(([name, value]) => ({ name, value }));
  const c = s.condition_distribution;

  return (
    <>
      <div className="page-head"><div><h1>Dashboard</h1><span className="muted">Fleet health and maintenance overview</span></div></div>
      <div className="grid g4" style={{ marginBottom: 16 }}>
        <StatCard label="Total assets" value={s.total_assets} sub={`${s.assets_by_status.active || 0} active`} />
        <StatCard label="Critical assets" value={c.Critical} tone={c.Critical ? "crit" : "ok"} sub={`${c.Warning} in Warning`} />
        <StatCard label="Open maintenance tasks" value={s.open_tasks} sub={`${s.high_or_critical_open_tasks} high / critical priority`} />
        <StatCard label="Overdue tasks" value={s.overdue_tasks} tone={s.overdue_tasks ? "warn" : "ok"} sub="open tasks past due date" />
      </div>
      <div className="grid g4" style={{ marginBottom: 16 }}>
        <StatCard label="Avg. est. remaining life" value={s.average_rul_days != null ? `${s.average_rul_days} d` : "–"} sub="model estimate" />
        <StatCard label="Maintenance cost" value={fmtMoney(s.total_maintenance_cost)} sub="completed work" />
        <StatCard label="Downtime" value={`${s.total_downtime_hours} h`} sub="completed work" />
        <StatCard label="Sensor readings" value={s.total_readings.toLocaleString()} sub="stored in database" />
      </div>

      <div className="grid g-main" style={{ marginBottom: 16 }}>
        <div className="card">
          <h2>Maintenance activity by month</h2>
          <div style={{ height: 270 }}>
            <ResponsiveContainer><BarChart data={months}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="month" fontSize={12} /><YAxis fontSize={12} allowDecimals={false} /><Tooltip /><Legend />
              <Bar isAnimationActive={false} dataKey="tasks" name="Scheduled" fill="#2f6fd6" radius={[4, 4, 0, 0]} /><Bar isAnimationActive={false} dataKey="completed" name="Completed" fill="#2e9e6b" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer>
          </div>
        </div>
        <div className="card">
          <h2>Condition distribution</h2>
          <div style={{ height: 270 }}>
            <ResponsiveContainer><PieChart><Pie isAnimationActive={false} data={dist} dataKey="value" nameKey="name" innerRadius={55} outerRadius={90} paddingAngle={2} label={({ name, value }) => `${name} ${value}`}>
              {dist.map((d) => <Cell key={d.name} fill={COLORS[d.name]} />)}</Pie><Tooltip /></PieChart></ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="grid g-main">
        <div className="card">
          <h2>Assets needing review</h2>
          {s.top_risk_assets.length === 0 ? <p className="muted">No assets are currently predicted as Warning or Critical.</p> : (
            <div className="table-wrap"><table><thead><tr><th>Asset</th><th>Condition</th><th>Est. remaining life</th><th>Open tasks</th></tr></thead><tbody>
              {s.top_risk_assets.map((a) => (
                <tr key={a.asset_id}><td><Link to={`/assets/${a.asset_id}`}><b>{a.asset_id}</b></Link> <span className="muted">{a.asset_name}</span></td>
                  <td><Badge value={a.condition} /></td><td>{a.rul_display}</td><td>{a.open_tasks}</td></tr>))}
            </tbody></table></div>)}
          <div className="disclaimer">Predictions are model estimates on synthetic training data — a technician must review before any action.</div>
        </div>
        <div className="card">
          <h2>Fleet sensor trend (30 days)</h2>
          <div style={{ height: 230 }}>
            <ResponsiveContainer><LineChart data={trend}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="date" fontSize={11} tickFormatter={(d) => d.slice(5)} /><YAxis yAxisId="l" fontSize={11} domain={["auto", "auto"]} /><YAxis yAxisId="r" orientation="right" fontSize={11} domain={["auto", "auto"]} /><Tooltip /><Legend />
              <Line isAnimationActive={false} yAxisId="l" type="monotone" dataKey="avg_temperature" name="Avg temp °C" stroke="#d64545" dot={false} /><Line isAnimationActive={false} yAxisId="r" type="monotone" dataKey="avg_vibration" name="Avg vibration" stroke="#2f6fd6" dot={false} /></LineChart></ResponsiveContainer>
          </div>
        </div>
      </div>
    </>
  );
}
