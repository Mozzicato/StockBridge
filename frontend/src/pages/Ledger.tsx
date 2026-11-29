import { useEffect, useState } from "react";
import { api, fmt } from "../api";
import { useApp } from "../ctx";
import { Empty } from "../ui";

const BUCKET_HELP: Record<string, string> = {
  supplier: "entered the network from suppliers", on_hand: "usable on shelves", reserved: "promised to approved transfers",
  in_transit: "on the road between facilities", consumed: "issued to wards", expired: "written off at expiry",
  damaged: "written off as damaged", loss: "lost in transit", variance: "stock-count corrections",
};

export default function Ledger() {
  const { tick, who, toast, setWho } = useApp();
  const [v, setV] = useState<any>(null);
  const [events, setEvents] = useState<any[]>([]);
  const [audit, setAudit] = useState<any[]>([]);
  useEffect(() => {
    api("/api/ledger/verify").then(setV).catch((e) => toast(e.message, true));
    const ev = who.role === "coordinator" ? "/api/events?limit=30" : who.facility ? `/api/events?facility_id=${who.facility}&limit=30` : null;
    if (ev) api(ev).then(setEvents).catch(() => setEvents([])); else setEvents([]);
    api("/api/audit?limit=40").then(setAudit).catch(() => setAudit([]));
  }, [tick, who.key, toast]);
  if (!v) return <Empty>Verifying…</Empty>;
  return (
    <>
      <div className="grid g2">
        <div className="card">
          <div className="card-h"><h2>Nothing appears or vanishes</h2><span className={"pill " + (v.ok ? "ok" : "critical")}>{v.ok ? "Ledger balanced" : "Integrity error"}</span></div>
          <div className="card-b col small">
            <div>Stock is never edited, only moved. Every event is a set of postings between buckets that sums to zero for each batch, so units can't appear or vanish. Corrections are reversal events.</div>
            <div className="row wrap" style={{ gap: 24 }}>
              <div><div className="tiny muted">Events</div><div className="big">{fmt(v.events)}</div></div>
              <div><div className="tiny muted">Postings</div><div className="big">{fmt(v.postings)}</div></div>
              <div><div className="tiny muted">Unbalanced events</div><div className="big" style={{ color: v.unbalanced_events ? "var(--crit)" : "var(--ok)" }}>{v.unbalanced_events}</div></div>
              <div><div className="tiny muted">Negative balances</div><div className="big" style={{ color: v.negative_balances ? "var(--crit)" : "var(--ok)" }}>{v.negative_balances}</div></div>
            </div>
          </div>
        </div>
        <div className="card">
          <div className="card-h"><h2>Where every unit is right now</h2><span className="sub">network-wide bucket totals · sum = {v.network_sum}</span></div>
          <table className="t small"><tbody>
            {Object.entries(v.bucket_totals).sort((a: any, b: any) => a[1] - b[1]).map(([k, n]: any) => (
              <tr key={k}><td className="mono">{k}</td><td className="muted">{BUCKET_HELP[k]}</td><td className="num mono">{fmt(n)}</td></tr>
            ))}
          </tbody></table>
        </div>
      </div>
      <details className="card fold">
        <summary>Raw ledger events and audit log</summary>
      <div className="grid g2" style={{ padding: 16 }}>
        <div className="card">
          <div className="card-h"><h2>Latest ledger events</h2><span className="sub">{who.role === "coordinator" ? "whole network" : who.facility || ""}</span></div>
          <div style={{ maxHeight: 460, overflow: "auto" }}>
            {events.length === 0 && <Empty>{who.role === "logistics" ? "Riders don't read stock ledgers." : "No events"} {who.role !== "coordinator" && <button className="btn sm" onClick={() => setWho("coord")}>Act as coordinator</button>}</Empty>}
            {events.map((e) => (
              <div key={e.id} className="opp">
                <div className="row small"><span className="pill plain">{e.type}</span><b>{e.facility_id}</b><span>{e.resource_id}</span><span className="muted">{e.reference}</span>
                  <span className="tiny muted right">{e.recorded_at.replace("T", " ").slice(0, 16)} · {e.source} · {e.actor}</span></div>
                <div className="posting">{e.postings.map((p: any, i: number) => <span key={i} style={{ marginRight: 12 }}>
                  {p.facility_id ?? "—"}:{p.bucket} <span className={p.qty > 0 ? "pos" : "neg"}>{p.qty > 0 ? "+" : ""}{p.qty}</span></span>)}</div>
              </div>
            ))}
          </div>
        </div>
        <div className="card">
          <div className="card-h"><h2>Audit log</h2><span className="sub">who did what, as which role</span></div>
          <div style={{ maxHeight: 460, overflow: "auto" }}>
            <table className="t small"><thead><tr><th>When</th><th>Who</th><th>Action</th><th>Entity</th></tr></thead><tbody>
              {audit.map((a, i) => <tr key={i}><td className="mono tiny">{a.at.replace("T", " ").slice(5, 16)}</td><td>{a.actor}<div className="tiny muted">{a.role}{a.facility_id ? ` · ${a.facility_id}` : ""}</div></td>
                <td>{a.action}</td><td className="mono tiny">{a.entity}</td></tr>)}
            </tbody></table>
            {audit.length === 0 && <Empty>No actions yet in this session</Empty>}
          </div>
        </div>
      </div>
      </details>
    </>
  );
}
