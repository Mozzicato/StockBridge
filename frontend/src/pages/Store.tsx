import { Fragment, useEffect, useState } from "react";
import { Area, AreaChart, ResponsiveContainer, Tooltip as RTooltip, XAxis, YAxis } from "recharts";
import { api, fmt, ngn } from "../api";
import { useApp } from "../ctx";
import { Confidence, DosBar, Empty, Status } from "../ui";

const ACTIONS = [
  { id: "issue", label: "Issue to ward" },
  { id: "receive", label: "Receive delivery" },
  { id: "count", label: "Physical count" },
  { id: "write-off", label: "Write off" },
];

function ActionForm({ row, facility }: { row: any; facility: string }) {
  const { submitOp } = useApp();
  const [kind, setKind] = useState("issue");
  const [qty, setQty] = useState("");
  const [dept, setDept] = useState("Maternity");
  const [batch, setBatch] = useState("");
  const [exp, setExp] = useState("");
  const [reason, setReason] = useState("damaged");
  const submit = async () => {
    const n = parseInt(qty, 10);
    if (Number.isNaN(n) || n < 0) return;
    const op: Record<string, unknown> = { facility_id: facility, resource_id: row.resource_id, qty: n };
    if (kind === "issue") op.department = dept;
    if (kind === "receive") Object.assign(op, { batch_no: batch, expiry_date: exp });
    if (kind === "write-off") op.reason = reason;
    const label = `${ACTIONS.find((a) => a.id === kind)!.label.toLowerCase()} · ${n} ${row.unit}s ${row.resource}`;
    if (await submitOp(kind, op, label)) setQty("");
  };
  return (
    <div className="col">
      <div className="row wrap">
        {ACTIONS.map((a) => <button key={a.id} className={"btn sm" + (kind === a.id ? " primary" : "")} onClick={() => setKind(a.id)}>{a.label}</button>)}
      </div>
      <div className="row wrap" style={{ alignItems: "flex-end" }}>
        <label className="f">{kind === "count" ? "Counted on shelf" : "Quantity"} ({row.unit}s)
          <input className="input mono" style={{ width: 120 }} value={qty} onChange={(e) => setQty(e.target.value)} inputMode="numeric" /></label>
        {kind === "issue" && <label className="f">Department
          <select className="input" value={dept} onChange={(e) => setDept(e.target.value)}>
            {["Maternity", "Labour ward", "Emergency", "Outpatient", "Surgery", "Paediatrics", "Medical ward"].map((d) => <option key={d}>{d}</option>)}
          </select></label>}
        {kind === "receive" && <>
          <label className="f">Batch no.<input className="input mono" style={{ width: 130 }} value={batch} onChange={(e) => setBatch(e.target.value)} /></label>
          <label className="f">Expiry<input className="input" type="date" value={exp} onChange={(e) => setExp(e.target.value)} /></label>
        </>}
        {kind === "write-off" && <label className="f">Reason
          <select className="input" value={reason} onChange={(e) => setReason(e.target.value)}><option value="damaged">Damaged</option><option value="expired">Expired</option></select></label>}
        <button className="btn primary" onClick={submit}>Record</button>
      </div>
      <div className="tiny muted">Every action is an append-only ledger event. Mistakes are corrected with a reversal, never by editing history.</div>
    </div>
  );
}

function Detail({ row, facility }: { row: any; facility: string }) {
  const { tick, openMatch } = useApp();
  const [events, setEvents] = useState<any[]>([]);
  useEffect(() => {
    api(`/api/events?facility_id=${facility}&resource_id=${row.resource_id}&limit=12`).then(setEvents).catch(() => setEvents([]));
  }, [facility, row.resource_id, tick]);
  const series = row.demand_series.map((v: number, i: number) => ({ d: i - row.demand_series.length + 1, v }));
  return (
    <div className="grid g2" style={{ padding: "6px 4px 10px" }}>
      <div className="col" style={{ gap: 12 }}>
        <ActionForm row={row} facility={facility} />
        <div>
          <div className="small b">Lots on hand (first-expiry-first-out)</div>
          <table className="t small"><thead><tr><th>Batch</th><th>Expiry</th><th className="num">Qty</th><th className="num">Won't be used in time</th></tr></thead>
            <tbody>{row.lots.map((l: any) => (
              <tr key={l.batch_id}><td className="mono">{l.batch_no}</td><td className="mono">{l.expiry_date} <span className="muted">({l.days_left}d)</span></td>
                <td className="num mono">{fmt(l.qty)}</td><td className="num mono" style={{ color: l.at_risk ? "var(--crit)" : undefined }}>{l.at_risk || "—"}</td></tr>
            ))}{row.lots.length === 0 && <tr><td colSpan={4} className="muted">No usable stock</td></tr>}</tbody></table>
        </div>
        {["critical", "at_risk"].includes(row.status) && (
          <button className="btn primary" onClick={() => openMatch({ recipient: facility, resource: row.resource_id })}>Find supply in the network</button>
        )}
      </div>
      <div className="col" style={{ gap: 12 }}>
        <div>
          <div className="small b">Daily demand, last 28 days <span className="muted">(issues + unmet requests)</span></div>
          <div style={{ height: 120 }}>
            <ResponsiveContainer>
              <AreaChart data={series} margin={{ top: 8, right: 4, left: -24, bottom: 0 }}>
                <XAxis dataKey="d" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 10 }} />
                <RTooltip formatter={(v: number) => [v, "units"]} labelFormatter={(l) => `day ${l}`} />
                <Area dataKey="v" stroke="#0b6e5a" fill="#e3f2ed" strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
        <div>
          <div className="small b">Recent ledger events <span className="muted">(each balances to zero)</span></div>
          <div className="col" style={{ gap: 6, maxHeight: 230, overflow: "auto" }}>
            {events.map((e) => (
              <div key={e.id} style={{ borderBottom: "1px solid var(--line-2)", paddingBottom: 5 }}>
                <div className="row small"><span className="pill plain">{e.type}</span><span>{e.reference || ""}</span>
                  <span className="muted tiny right">{e.occurred_at.replace("T", " ").slice(0, 16)} · {e.source} · {e.actor}</span></div>
                <div className="posting">{e.postings.filter((p: any) => p.facility_id === facility || p.facility_id === null).map((p: any, i: number) => (
                  <span key={i} style={{ marginRight: 12 }}>{p.bucket} <span className={p.qty > 0 ? "pos" : "neg"}>{p.qty > 0 ? "+" : ""}{p.qty}</span></span>))}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

export default function Store() {
  const { who, tick, meta, toast } = useApp();
  const [fac, setFac] = useState<string>(who.facility || "SUR");
  const [d, setD] = useState<any>(null);
  const [open, setOpen] = useState<string | null>(null);
  useEffect(() => { if (who.facility) setFac(who.facility); }, [who.facility]);
  useEffect(() => {
    api(`/api/facilities/${fac}/stock`).then(setD).catch((e) => { setD(null); toast(e.message, true); });
  }, [fac, tick, who.key, toast]);

  return (
    <>
      <div className="row wrap">
        {who.role === "coordinator" || who.role === "logistics" ? (
          <label className="f" style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>Facility
            <select className="input" value={fac} onChange={(e) => setFac(e.target.value)}>
              {meta?.facilities.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
            </select></label>
        ) : <span className="muted small">Your facility's private stock ledger. Other facilities only see status and availability bands.</span>}
      </div>
      {!d ? <Empty>{who.role === "logistics" ? "Logistics riders don't see facility stock." : "Loading…"}</Empty> : (
        <div className="card">
          <div className="card-h"><h2>{d.facility.name}</h2><span className="sub">{d.facility.kind} · {d.facility.area}{!d.facility.cold_chain && " · no verified cold storage"}</span>
            <span className="small muted right">Click a row to record activity</span></div>
          <div style={{ overflowX: "auto" }}>
            <table className="t">
              <thead><tr><th>Item</th><th>Status</th><th className="num">Usable</th><th className="num">Demand/day</th><th style={{ width: 150 }}>Days of stock · resupply</th>
                <th className="num">Expiring unused</th><th>Data</th><th className="num">Can share</th></tr></thead>
              <tbody>
                {d.rows.map((r: any) => (
                  <Fragment key={r.resource_id}>
                    <tr className={"click" + (open === r.resource_id ? " open" : "")} onClick={() => setOpen(open === r.resource_id ? null : r.resource_id)}>
                      <td><div className="b">{r.resource}</div><div className="tiny muted">{r.unit}{r.cold_chain ? " · cold chain" : ""}{r.unmet_28d ? ` · ${r.unmet_28d} unmet requests` : ""}</div></td>
                      <td><Status s={r.status} /></td>
                      <td className="num mono">{fmt(r.usable)}{r.reserved ? <div className="tiny muted">+{r.reserved} reserved</div> : null}</td>
                      <td className="num mono">{r.daily_demand}</td>
                      <td><div className="row small mono" style={{ justifyContent: "space-between" }}><span>{r.days_of_stock}d</span><span className="muted">{r.replenish_days}d</span></div>
                        <DosBar dos={r.days_of_stock} replenish={r.replenish_days} status={r.status} /></td>
                      <td className="num mono" style={{ color: r.expiry_at_risk ? "var(--crit)" : undefined }}>{r.expiry_at_risk ? `${fmt(r.expiry_at_risk)} · ${ngn(r.expiry_at_risk_value)}` : "—"}</td>
                      <td><Confidence v={r.confidence} days={r.days_since_count} /></td>
                      <td className="num mono">{r.transferable || "—"}</td>
                    </tr>
                    {open === r.resource_id && <tr><td colSpan={8} style={{ background: "#fbfcfb" }}><Detail row={r} facility={fac} /></td></tr>}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </>
  );
}
