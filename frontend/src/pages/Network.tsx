import { useEffect, useState } from "react";
import { CircleMarker, MapContainer, Polyline, TileLayer, Tooltip } from "react-leaflet";
import { api, fmt, ngn, STATUS_COLOR } from "../api";
import { useApp } from "../ctx";
import { Confidence, Empty, Status } from "../ui";

export default function Network() {
  const { tick, openMatch, who, toast } = useApp();
  const [d, setD] = useState<any>(null);
  const [integrity, setIntegrity] = useState<any>(null);

  useEffect(() => {
    api("/api/network").then(setD).catch((e) => toast(e.message, true));
    api("/api/ledger/verify").then(setIntegrity).catch(() => null);
  }, [tick, who.key, toast]);

  if (!d) return <Empty>Loading network…</Empty>;
  const k = d.kpis;
  const fac = Object.fromEntries(d.facilities.map((f: any) => [f.id, f]));
  const worst = (f: any) => (f.critical ? "critical" : f.at_risk ? "at_risk" : f.watch ? "watch" : "normal");
  const rescues = d.opportunities.filter((o: any) => o.type === "expiry_rescue");
  const rescueValue = rescues.reduce((s: number, o: any) => s + o.value_rescued, 0);

  return (
    <>
      <div className="kpis">
        <div className="card kpi"><div className="label"><span className="pill critical">Critical</span> items</div>
          <div className="value" style={{ color: "var(--crit)" }}>{k.critical}</div><div className="hint">will run out before resupply</div></div>
        <div className="card kpi"><div className="label">Expiry value at risk</div>
          <div className="value">{ngn(k.expiry_value_at_risk)}</div><div className="hint">{fmt(k.expiry_units_at_risk)} units won't be used in time</div></div>
        <div className="card kpi"><div className="label">Rescue matches ready</div>
          <div className="value" style={{ color: "var(--brand)" }}>{rescues.length}</div><div className="hint">{ngn(rescueValue)} of stock saved from waste</div></div>
        <div className="card kpi"><div className="label">Stale stock records</div>
          <div className="value">{k.stale_records}</div><div className="hint">need a physical count before sharing</div></div>
        <div className="card kpi"><div className="label">Ledger integrity</div>
          <div className="value" style={{ color: integrity?.ok ? "var(--ok)" : "var(--crit)" }}>{integrity ? (integrity.ok ? "Balanced" : "Error") : "…"}</div>
          <div className="hint">{integrity ? `${fmt(integrity.events)} events · net ${integrity.network_sum}` : ""}</div></div>
      </div>

      <div className="grid g-main">
        <div className="card">
          <div className="card-h"><h2>Lagos network</h2><span className="sub">12 facilities · public, private & primary care</span>
            <div className="legend right">
              {["critical", "at_risk", "watch", "normal"].map((s) => <span key={s}><i style={{ background: STATUS_COLOR[s] }} />{s.replace("_", " ")}</span>)}
              <span><i style={{ background: "var(--brand)", borderRadius: 2, height: 3, width: 14 }} />rescue route</span>
            </div>
          </div>
          <MapContainer center={[6.53, 3.45]} zoom={11} className="map" scrollWheelZoom={false}>
            <TileLayer attribution='&copy; OpenStreetMap contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
            {d.opportunities.filter((o: any) => o.donor_id).map((o: any, i: number) => (
              <Polyline key={i} positions={[[fac[o.donor_id].lat, fac[o.donor_id].lon], [fac[o.recipient_id].lat, fac[o.recipient_id].lon]]}
                pathOptions={{ color: o.type === "expiry_rescue" ? "#0b6e5a" : "#2b5fab", weight: 3, dashArray: "6 6" }}>
                <Tooltip sticky>{o.resource}: {o.offer} from {o.donor}</Tooltip>
              </Polyline>
            ))}
            {d.facilities.map((f: any) => (
              <CircleMarker key={f.id} center={[f.lat, f.lon]} radius={f.kind === "phc" ? 8 : f.kind === "private" ? 10 : 12}
                pathOptions={{ color: "#fff", weight: 2, fillColor: STATUS_COLOR[worst(f)], fillOpacity: .95 }}>
                <Tooltip direction="top">
                  <b>{f.name}</b><br />{f.kind.toUpperCase()} · {f.area}{!f.cold_chain && " · no cold chain"}<br />
                  {f.critical} critical · {f.at_risk} at risk · {f.shareable_items} items shareable
                  {f.expiry_value_at_risk > 0 && <><br />{ngn(f.expiry_value_at_risk)} expiring unused</>}
                </Tooltip>
              </CircleMarker>
            ))}
          </MapContainer>
        </div>

        <div className="card" style={{ display: "flex", flexDirection: "column", maxHeight: 512 }}>
          <div className="card-h"><h2>Recommended actions</h2><span className="sub">shortages the network can cover</span></div>
          <div style={{ overflow: "auto" }}>
            {d.opportunities.length === 0 && <Empty>No open shortages</Empty>}
            {d.opportunities.map((o: any, i: number) => (
              <div className="opp" key={i}>
                <div className="row">
                  {o.type === "expiry_rescue" && <span className="pill ok">Expiry rescue</span>}
                  {o.type === "shortage" && <span className="pill info">Shortage cover</span>}
                  {o.type === "escalate" && <span className="pill critical">Escalate to State CMS</span>}
                  <span className="tiny muted right">{o.score ? `match ${o.score}` : ""}</span>
                </div>
                <div className="title">{o.resource}</div>
                {o.donor_id ? (
                  <div className="flow"><span>{o.donor}</span><span className="arrow">→</span><b>{o.recipient}</b>
                    <span className="muted">· {o.offer} units · recipient has {o.days_of_stock} days left</span></div>
                ) : (
                  <div className="flow">No eligible donor. {o.recipient} short by {fmt(o.need)} units combined — one consolidated order instead of {o.facilities?.length} emergency buys.</div>
                )}
                <div className="row">
                  {o.value_rescued > 0 && <span className="small" style={{ color: "var(--brand)" }}>Saves {ngn(o.value_rescued)} from expiry</span>}
                  <button className="btn sm right" onClick={() => openMatch({ recipient: o.recipient_id, resource: o.resource_id })}>
                    {o.donor_id ? "Review match" : "See why"}</button>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="grid g2">
        <div className="card">
          <div className="card-h"><h2>Shortage alerts</h2><span className="sub">operational warnings, not clinical decisions</span></div>
          <div style={{ maxHeight: 380, overflow: "auto" }}>
            <table className="t">
              <thead><tr><th>Facility</th><th>Item</th><th>Status</th><th className="num">Days left</th><th /></tr></thead>
              <tbody>
                {d.alerts.slice(0, 30).map((r: any, i: number) => (
                  <tr key={i}>
                    <td>{r.facility}</td><td>{r.resource}</td><td><Status s={r.status} /></td>
                    <td className="num mono">{r.days_of_stock ?? "—"}</td>
                    <td><button className="btn sm" onClick={() => openMatch({ recipient: r.facility_id, resource: r.resource_id })}>Find supply</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
        <div className="card">
          <div className="card-h"><h2>Stock that will expire unused</h2><span className="sub">FEFO projection vs. each facility's own demand</span></div>
          <div style={{ maxHeight: 380, overflow: "auto" }}>
            <table className="t">
              <thead><tr><th>Facility</th><th>Item</th><th className="num">Units</th><th className="num">Value</th><th>First expiry</th></tr></thead>
              <tbody>
                {d.expiring.map((r: any, i: number) => (
                  <tr key={i}><td>{r.facility}</td><td>{r.resource}</td><td className="num mono">{fmt(r.expiry_at_risk)}</td>
                    <td className="num mono">{ngn(r.expiry_at_risk_value)}</td><td className="mono small">{r.first_risk_expiry}</td></tr>
                ))}
              </tbody>
            </table>
            {d.expiring.length === 0 && <Empty>Nothing projected to expire unused</Empty>}
          </div>
        </div>
      </div>
      <p className="tiny muted">Other facilities' stock is shown only as status and availability bands. Exact quantities stay private to each facility. <Confidence v={1} /> data confidence decays from the last physical count.</p>
    </>
  );
}
