import { useEffect, useState } from "react";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, fmt, ngn } from "../api";
import { useApp } from "../ctx";
import { Empty } from "../ui";

const BASE = "#9aa39f";
const SB = "#0b6e5a";

function Headline({ value, label, sub }: { value: string; label: string; sub: string }) {
  return (
    <div className="card kpi">
      <div className="big" style={{ color: SB }}>{value}</div>
      <div className="label">{label}</div>
      <div className="hint">{sub}</div>
    </div>
  );
}

function Cumulative({ data, k, title, money }: { data: any; k: string; title: string; money?: boolean }) {
  const rows = data.baseline.series.map((b: any, i: number) => ({ day: b.day, base: b[k], sb: data.stockbridge.series[i][k] }));
  return (
    <div className="card-b" style={{ height: 320, paddingBottom: 28 }}>
      <div className="small muted" style={{ marginBottom: 6 }}>{title}, added up over 90 days</div>
        <ResponsiveContainer>
          <LineChart data={rows} margin={{ top: 6, right: 12, left: money ? 18 : 0, bottom: 0 }}>
            <CartesianGrid stroke="#eeece6" vertical={false} />
            <XAxis dataKey="day" tick={{ fontSize: 11 }} tickLine={false} />
            <YAxis tick={{ fontSize: 11 }} tickLine={false} axisLine={false} tickFormatter={(v) => (money ? `₦${Math.round(v / 1000)}k` : v)} />
            <Tooltip formatter={(v: number) => (money ? ngn(v) : fmt(v))} labelFormatter={(l) => `Day ${l}`} />
            <Legend wrapperStyle={{ fontSize: 12 }} />
            <Line type="monotone" dataKey="base" name="Each facility alone" stroke={BASE} strokeWidth={2} dot={false} />
            <Line type="monotone" dataKey="sb" name="With StockBridge" stroke={SB} strokeWidth={2.5} dot={false} />
          </LineChart>
        </ResponsiveContainer>
    </div>
  );
}

export default function Impact() {
  const { tick, toast } = useApp();
  const [d, setD] = useState<any>(null);
  const [chart, setChart] = useState<"stockout_days" | "expired_value">("stockout_days");
  useEffect(() => { api("/api/impact").then(setD).catch((e) => toast(e.message, true)); }, [tick, toast]);
  if (!d) return <Empty>Running the 90-day network replay…</Empty>;
  const s = d.simulation;
  const b = s.baseline.metrics, m = s.stockbridge.metrics, rb = d.robustness, live = d.live;
  const r = (k: string) => `${rb[k].min}–${rb[k].max}`;

  return (
    <>
      <div className="lead">
        We replayed the same 12 facilities for 90 days twice, with identical demand and delivery delays: once with each facility on its own, once with StockBridge.
        Averaged over 10 different random runs:
      </div>
      <div className="kpis k4">
        <Headline value={`−${Math.round(rb.stockout_days_pct.mean)}%`} label="days without stock" sub={`range −${Math.round(rb.stockout_days_pct.min)}% to −${Math.round(rb.stockout_days_pct.max)}%`} />
        <Headline value={`−${Math.round(rb.unmet_pct.mean)}%`} label="patients' needs left unmet" sub={`range −${Math.round(rb.unmet_pct.min)}% to −${Math.round(rb.unmet_pct.max)}%`} />
        <Headline value={`−${Math.round(rb.expired_value_pct.mean)}%`} label="medicine value lost to expiry" sub={`range −${Math.round(rb.expired_value_pct.min)}% to −${Math.round(rb.expired_value_pct.max)}%`} />
        <Headline value={`₦${(rb.emergency_spend_saved.mean / 1e6).toFixed(1)}M`} label="emergency buying avoided per quarter" sub={`about ${Math.round(rb.emergency_purchases_avoided.mean)} fewer emergency purchases`} />
      </div>
      <div className="card">
        <div className="card-h">
          <div className="tabs">
            <button className={chart === "stockout_days" ? "on" : ""} onClick={() => setChart("stockout_days")}>Days without stock</button>
            <button className={chart === "expired_value" ? "on" : ""} onClick={() => setChart("expired_value")}>Medicine expired</button>
          </div>
          <span className="sub right">one example run</span>
        </div>
        <Cumulative data={s} k={chart} title={chart === "stockout_days" ? "Days without stock" : "Value of medicine expired"} money={chart === "expired_value"} />
      </div>

      <details className="card fold">
        <summary>The trade-off: transport emissions go up</summary>
        <div className="card-b col small">
          <div>Saved medicine weighs little ({fmt(b.waste_kg - m.waste_kg, 1)} kg of waste avoided), but courier runs add road kilometres. Total CO₂e goes from {fmt(b.co2e_kg)} to {fmt(m.co2e_kg)} kg
            (+{Math.abs(rb.co2e_pct.mean)}% on average). We already group transfers into one courier run every 3 days ({m.trips} trips a quarter). Next: share existing distributor vehicles and use electric motorbikes.</div>
        </div>
      </details>
      <details className="card fold">
        <summary>Full results across all 10 runs</summary>
        <table className="t small"><thead><tr><th>Result</th><th className="num">Average</th><th className="num">Range</th></tr></thead><tbody>
          <tr><td>Stockout days avoided</td><td className="num mono">{rb.stockout_days_pct.mean}%</td><td className="num mono muted">{r("stockout_days_pct")}%</td></tr>
          <tr><td>Unmet demand avoided</td><td className="num mono">{rb.unmet_pct.mean}%</td><td className="num mono muted">{r("unmet_pct")}%</td></tr>
          <tr><td>Expired value avoided</td><td className="num mono">{rb.expired_value_pct.mean}%</td><td className="num mono muted">{r("expired_value_pct")}%</td></tr>
          <tr><td>Pharmaceutical waste avoided</td><td className="num mono">{rb.waste_pct.mean}%</td><td className="num mono muted">{r("waste_pct")}%</td></tr>
          <tr><td>Emergency buys avoided per quarter</td><td className="num mono">{rb.emergency_purchases_avoided.mean}</td><td className="num mono muted">{r("emergency_purchases_avoided")}</td></tr>
          <tr><td>Emergency spend saved per quarter</td><td className="num mono">{ngn(rb.emergency_spend_saved.mean)}</td><td className="num mono muted" /></tr>
        </tbody></table>
      </details>
      <details className="card fold">
        <summary>From transfers completed in this demo ({live.transfers_completed})</summary>
        <table className="t small"><tbody>
          <tr><td>Units delivered</td><td className="num mono">{fmt(live.units_delivered)}</td></tr>
          <tr><td>Units saved from expiry</td><td className="num mono">{fmt(live.rescued_units)} ({ngn(live.value_rescued_ngn)})</td></tr>
          <tr><td>Emergency purchases avoided</td><td className="num mono">{ngn(live.procurement_avoided_ngn)}</td></tr>
          <tr><td>Stockout days avoided</td><td className="num mono">{fmt(live.stockout_days_avoided, 1)}</td></tr>
          <tr><td>Waste avoided</td><td className="num mono">{fmt(live.waste_kg_avoided, 2)} kg</td></tr>
        </tbody></table>
      </details>
      <details className="card fold">
        <summary>SDG targets and assumptions</summary>
        <div className="card-b small">
          SDG 12.5 less waste from expiry · 12.4 fewer expired drugs needing hazardous disposal · 12.2 efficient use of procured stock · 12.6 auditable reporting · 3.8 access to essential medicines.
          <div className="muted" style={{ marginTop: 6 }}>{d.assumptions.note} CO₂e factors: {d.assumptions.co2e_kg_per_kg_pharma_waste} kg/kg waste, {d.assumptions.co2e_kg_per_vehicle_km} kg/vehicle-km, {d.assumptions.emergency_procurement_trip_km} km per emergency buy.</div>
        </div>
      </details>
    </>
  );
}
