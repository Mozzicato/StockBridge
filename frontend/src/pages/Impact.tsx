import { useEffect, useState } from "react";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, fmt, ngn } from "../api";
import { useApp } from "../ctx";
import { Empty } from "../ui";

const BASE = "#9aa39f";
const SB = "#0b6e5a";

function Compare({ label, base, sb, money, lowerBetter = true }: { label: string; base: number; sb: number; money?: boolean; lowerBetter?: boolean }) {
  const pct = base ? Math.round((100 * (base - sb)) / base) : 0;
  const good = lowerBetter ? sb <= base : sb >= base;
  const f = (v: number) => (money ? ngn(v) : fmt(v));
  return (
    <div className="card kpi">
      <div className="label">{label}</div>
      <div className="row" style={{ alignItems: "baseline", gap: 10, marginTop: 6 }}>
        <span className="big" style={{ color: SB }}>{f(sb)}</span>
        <span className={"b delta " + (good ? "good" : "bad")}>{pct > 0 ? "−" : "+"}{Math.abs(pct)}%</span>
      </div>
      <div className="hint">without StockBridge: <span className="mono">{f(base)}</span></div>
    </div>
  );
}

function Cumulative({ data, k, title, money }: { data: any; k: string; title: string; money?: boolean }) {
  const rows = data.baseline.series.map((b: any, i: number) => ({ day: b.day, base: b[k], sb: data.stockbridge.series[i][k] }));
  return (
    <div className="card">
      <div className="card-h"><h2>{title}</h2><span className="sub">cumulative over 90 days</span></div>
      <div className="card-b" style={{ height: 250 }}>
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
    </div>
  );
}

export default function Impact() {
  const { tick, toast } = useApp();
  const [d, setD] = useState<any>(null);
  useEffect(() => { api("/api/impact").then(setD).catch((e) => toast(e.message, true)); }, [tick, toast]);
  if (!d) return <Empty>Running the 90-day network replay…</Empty>;
  const s = d.simulation;
  const b = s.baseline.metrics, m = s.stockbridge.metrics, rb = d.robustness, live = d.live;
  const r = (k: string) => `${rb[k].min}–${rb[k].max}`;

  return (
    <>
      <div className="callout good">
        <b>How we measure:</b> the same 12-facility network replayed for 90 days with identical demand, supply delays, partial and short-dated deliveries.
        Once with every facility managing alone, once with StockBridge's daily matching. Only the policy differs. Then repeated across 10 independent random worlds.
      </div>
      <div className="kpis">
        <Compare label="Stockout days (item × facility)" base={b.stockout_days} sb={m.stockout_days} />
        <Compare label="Patient demand left unmet (units)" base={b.unmet_units} sb={m.unmet_units} />
        <Compare label="Medicines expired (value)" base={b.expired_value} sb={m.expired_value} money />
        <Compare label="Emergency purchases" base={b.emergency_purchases} sb={m.emergency_purchases} />
        <Compare label="Emergency procurement spend" base={b.emergency_spend} sb={m.emergency_spend} money />
      </div>
      <div className="grid g2">
        <Cumulative data={s} k="stockout_days" title="Stockout days" />
        <Cumulative data={s} k="expired_value" title="Value of medicines expired" money />
      </div>
      <div className="grid g3">
        <div className="card">
          <div className="card-h"><h2>Robustness</h2><span className="sub">range across 10 random worlds</span></div>
          <table className="t small"><tbody>
            <tr><td>Stockout days avoided</td><td className="num mono">{rb.stockout_days_pct.mean}%</td><td className="num mono muted">{r("stockout_days_pct")}%</td></tr>
            <tr><td>Unmet demand avoided</td><td className="num mono">{rb.unmet_pct.mean}%</td><td className="num mono muted">{r("unmet_pct")}%</td></tr>
            <tr><td>Expired value avoided</td><td className="num mono">{rb.expired_value_pct.mean}%</td><td className="num mono muted">{r("expired_value_pct")}%</td></tr>
            <tr><td>Pharma waste avoided</td><td className="num mono">{rb.waste_pct.mean}%</td><td className="num mono muted">{r("waste_pct")}%</td></tr>
            <tr><td>Emergency buys avoided / quarter</td><td className="num mono">{rb.emergency_purchases_avoided.mean}</td><td className="num mono muted">{r("emergency_purchases_avoided")}</td></tr>
            <tr><td>Emergency spend saved / quarter</td><td className="num mono">{ngn(rb.emergency_spend_saved.mean)}</td><td className="num mono muted" /></tr>
          </tbody></table>
        </div>
        <div className="card">
          <div className="card-h"><h2>The carbon trade-off</h2><span className="sub">reported, not hidden</span></div>
          <div className="card-b col small">
            <div>Medicines are light, so the waste avoided ({fmt(b.waste_kg - m.waste_kg, 1)} kg) carries little CO₂e. Courier runs between facilities add road kilometres.</div>
            <div className="row"><span>Transport + waste CO₂e</span><span className="right mono">{fmt(b.co2e_kg)} → {fmt(m.co2e_kg)} kg</span></div>
            <div className="row"><span>Courier trips (consolidated "bridge runs")</span><span className="right mono">{m.trips}</span></div>
            <div className="callout">Net transport emissions rise in this model (+{Math.abs(rb.co2e_pct.mean)}% mean across 10 worlds). Transfers are consolidated into scheduled runs every 3 days ({m.trips} courier trips per quarter for 12 facilities), with same-day runs only for urgent shortages. Next steps: routing with existing distributor vehicles and electric-motorbike dispatch. Embedded manufacturing emissions of replaced medicines are not counted, which favours the baseline.</div>
          </div>
        </div>
        <div className="card">
          <div className="card-h"><h2>Live in this demo</h2><span className="sub">from completed transfers</span></div>
          <table className="t small"><tbody>
            <tr><td>Transfers completed</td><td className="num mono">{live.transfers_completed}</td></tr>
            <tr><td>Units delivered</td><td className="num mono">{fmt(live.units_delivered)}</td></tr>
            <tr><td>Units rescued from expiry</td><td className="num mono">{fmt(live.rescued_units)}</td></tr>
            <tr><td>Value rescued</td><td className="num mono">{ngn(live.value_rescued_ngn)}</td></tr>
            <tr><td>Emergency purchases avoided</td><td className="num mono">{ngn(live.procurement_avoided_ngn)}</td></tr>
            <tr><td>Stockout days avoided</td><td className="num mono">{fmt(live.stockout_days_avoided, 1)}</td></tr>
            <tr><td>Waste avoided</td><td className="num mono">{fmt(live.waste_kg_avoided, 2)} kg</td></tr>
          </tbody></table>
        </div>
      </div>
      <div className="card card-b small">
        <b>SDG alignment.</b> 12.5: less pharmaceutical waste generated through expiry. 12.4: fewer expired drugs needing hazardous-waste disposal. 12.2: efficient use of procured stock. 12.6: auditable reporting by facilities.
        Also 3.8: access to essential medicines. <span className="muted">Assumptions: {d.assumptions.note} CO₂e factors: {d.assumptions.co2e_kg_per_kg_pharma_waste} kg/kg waste, {d.assumptions.co2e_kg_per_vehicle_km} kg/vehicle-km, {d.assumptions.emergency_procurement_trip_km} km per emergency buy.</span>
      </div>
    </>
  );
}
