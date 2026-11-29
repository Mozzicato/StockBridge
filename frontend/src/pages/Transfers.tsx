import { useEffect, useState } from "react";
import { api, fmt, newKey, ngn, PRESETS } from "../api";
import { useApp } from "../ctx";
import { Empty, Stepper } from "../ui";

function Card({ t }: { t: any }) {
  const { who, setWho, toast, refresh, offline, enqueue } = useApp();
  const [count, setCount] = useState("");
  const [qty, setQty] = useState(String(t.qty_reserved || t.qty_requested));
  const [cold, setCold] = useState(false);
  const [busy, setBusy] = useState(false);

  const act = async (action: string, body: any = {}) => {
    setBusy(true);
    try {
      await api(`/api/transfers/${t.id}/${action}`, { body });
      toast(`${t.id}: ${action} done`);
      refresh();
    } catch (e: any) { toast(e.message, true); }
    finally { setBusy(false); }
  };

  const receiveOffline = () => {
    enqueue({ kind: "transfer-receive", label: `receive ${t.id}`, op: {
      facility_id: t.to_facility, resource_id: t.resource_id, qty: parseInt(qty, 10), reference: t.id,
      idempotency_key: newKey(), occurred_at: new Date().toISOString().slice(0, 19) } });
    toast(`Receipt of ${t.id} saved on this device. It will sync when you're back online.`);
  };

  const isDonor = who.facility === t.from_facility;
  const isRecipient = who.facility === t.to_facility;
  const pharmacistDonor = isDonor && who.role === "pharmacist";
  const staff = ["storekeeper", "pharmacist"].includes(who.role);
  const switchTo = (fac: string, roles: string[]) => PRESETS.find((p) => p.facility === fac && roles.includes(p.role)) ||
    (roles.includes("logistics") ? PRESETS.find((p) => p.role === "logistics") : undefined);
  const Switch = ({ fac, roles, why }: { fac: string; roles: string[]; why: string }) => {
    const p = switchTo(fac, roles);
    return p ? <button className="btn sm" onClick={() => setWho(p.key)}>Act as {p.label} to {why}</button> : <span className="small muted">Waiting for {why}</span>;
  };
  const imp = t.impact || {};

  return (
    <div className="card">
      <div className="card-h">
        <span className="mono b">{t.id}</span>
        {t.reason === "expiry_rescue" ? <span className="pill ok">Saves expiring stock</span> : <span className="pill info">Covers a shortage</span>}
        {t.cold_chain && <span className="pill info">Cold chain</span>}
        <span className="sub">{t.resource}</span>
        <span className="right small muted">~{t.travel_min} min away</span>
      </div>
      <div className="card-b col" style={{ gap: 12 }}>
        <div className="flow" style={{ fontSize: 14 }}><b>{t.from_name}</b><span className="arrow">→</span><b>{t.to_name}</b>
          <span className="muted">· {fmt(t.qty_reserved || t.qty_requested)} {t.unit}s{t.qty_received ? ` · ${t.qty_received} received` : ""}</span></div>
        <Stepper history={t.history} status={t.status} />

        {t.status === "REQUESTED" && (pharmacistDonor ? (
          <div className="row wrap" style={{ alignItems: "flex-end" }}>
            {imp.needs_verification && <label className="f">Stock figure is stale. Count on shelf first
              <input className="input mono" style={{ width: 120 }} value={count} onChange={(e) => setCount(e.target.value)} /></label>}
            <button className="btn primary" disabled={busy} onClick={() => act("approve", count ? { counted_qty: parseInt(count, 10) } : {})}>Verify & approve release</button>
            <button className="btn danger" disabled={busy} onClick={() => act("reject", { note: "Declined by donor" })}>Decline</button>
          </div>) : <Switch fac={t.from_facility} roles={["pharmacist"]} why="approve" />)}

        {t.status === "RESERVED" && ((isDonor && staff) || who.role === "logistics" ? (
          <div className="row wrap">
            {t.cold_chain && <label className="row small"><input type="checkbox" checked={cold} onChange={(e) => setCold(e.target.checked)} /> Cold box packed, temperature logger on</label>}
            <button className="btn primary" disabled={busy} onClick={() => act("dispatch", { cold_chain_confirmed: cold })}>Record dispatch</button>
            <button className="btn" disabled={busy} onClick={() => act("cancel", { note: "Cancelled before dispatch" })}>Cancel & release</button>
          </div>) : <Switch fac={t.from_facility} roles={["storekeeper", "logistics"]} why="dispatch" />)}

        {t.status === "DISPATCHED" && (isRecipient && staff ? (
          <div className="row wrap" style={{ alignItems: "flex-end" }}>
            <label className="f">Quantity received<input className="input mono" style={{ width: 110 }} value={qty} onChange={(e) => setQty(e.target.value)} /></label>
            {offline ? <button className="btn primary" onClick={receiveOffline}>Confirm receipt (offline)</button>
              : <button className="btn primary" disabled={busy} onClick={() => act("receive", { qty_received: parseInt(qty, 10) })}>Confirm receipt</button>}
            <span className="small muted">Stock stays "in transit" until the recipient confirms. It's never available at both ends.</span>
          </div>) : <Switch fac={t.to_facility} roles={["storekeeper"]} why="confirm receipt" />)}

        {["COMPLETED", "DISPUTED"].includes(t.status) && (
          <div className={"callout " + (t.status === "COMPLETED" ? "good" : "bad")}>
            {t.status === "COMPLETED" ? "Both ledgers reconciled." : `${t.qty_reserved - t.qty_received} unit(s) recorded as transit loss for investigation.`}
            {" "}Delivered <b>{imp.units_delivered}</b> · rescued from expiry <b>{imp.rescued_units}</b> ({ngn(imp.value_rescued_ngn || 0)}) ·
            ~<b>{imp.stockout_days_avoided}</b> stockout days avoided · emergency purchase avoided {ngn(imp.procurement_avoided_ngn || 0)}
          </div>
        )}
        <details><summary className="small muted" style={{ cursor: "pointer" }}>Batches and history</summary>
          {t.allocations?.length > 0 && <div className="tiny muted mono" style={{ padding: "4px 0" }}>Batches: {t.allocations.map((a: any) => `${a.batch_no} ×${a.qty} (exp ${a.expiry_date})`).join(", ")}</div>}
          {t.history.map((h: any, i: number) => <div key={i} className="small" style={{ padding: "3px 0" }}>
            <span className="mono tiny muted">{h.at.replace("T", " ").slice(0, 16)}</span> <b>{h.status}</b> · {h.actor} {h.note && <span className="muted">· {h.note}</span>}</div>)}
        </details>
      </div>
    </div>
  );
}

export default function Transfers() {
  const { who, tick, toast, queue, offline } = useApp();
  const [list, setList] = useState<any[] | null>(null);
  useEffect(() => {
    const q = who.facility ? `?facility_id=${who.facility}` : "";
    api(`/api/transfers${q}`).then(setList).catch((e) => toast(e.message, true));
  }, [tick, who.key, toast]);
  return (
    <>
      {offline && <div className="callout">You're offline. Actions are saved on this device with a unique key and replayed exactly once when you reconnect. {queue.length} queued.</div>}
      {!list ? <Empty>Loading…</Empty> : list.length === 0 ? (
        <div className="card"><Empty>No transfers yet. Open <b>Network → Review match</b> to request one.</Empty></div>
      ) : list.map((t) => <Card key={t.id + t.status} t={t} />)}
    </>
  );
}
