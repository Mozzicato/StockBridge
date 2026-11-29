import { useEffect, useState } from "react";
import { CircleMarker, MapContainer, Polyline, TileLayer, Tooltip } from "react-leaflet";
import { api, fmt, ngn, STATUS_COLOR } from "../api";
import { useApp } from "../ctx";
import { Empty, Status } from "../ui";

function Action({ o }: { o: any }) {
  const { openMatch } = useApp();
  const open = () => openMatch({ recipient: o.recipient_id, resource: o.resource_id });
  if (!o.donor_id) {
    return (
      <div className="opp esc">
        <div className="row"><span className="pill critical">Needs a supplier order</span></div>
        <div className="title">{o.resource}</div>
        <div className="say">No nearby facility can spare it. {o.facilities?.length} facilities are short by {fmt(o.need)} in total, so place one combined order.</div>
        <div className="row"><button className="btn sm right" onClick={open}>See why</button></div>
      </div>
    );
  }
  return (
    <div className="opp">
      <div className="row">
        {o.type === "expiry_rescue" ? <span className="pill ok">Saves expiring stock</span> : <span className="pill info">Covers a shortage</span>}
        {o.value_rescued > 0 && <span className="small save right">saves {ngn(o.value_rescued)}</span>}
      </div>
      <div className="title">{o.resource}</div>
      <div className="say">Send <b>{fmt(o.offer)}</b> from {o.donor} to <b>{o.recipient}</b>, which runs out in {o.days_of_stock} days.</div>
      <div className="row"><button className="btn primary sm right" onClick={open}>Review match</button></div>
    </div>
  );
}

export default function Network() {
  const { tick, openMatch, who, toast } = useApp();
  const [d, setD] = useState<any>(null);
  const [tab, setTab] = useState<"low" | "exp">("low");
  const [all, setAll] = useState(false);

  useEffect(() => { api("/api/network").then(setD).catch((e) => toast(e.message, true)); }, [tick, who.key, toast]);

  if (!d) return <Empty>Loading network…</Empty>;
  const k = d.kpis;
  const fac = Object.fromEntries(d.facilities.map((f: any) => [f.id, f]));
  const worst = (f: any) => (f.critical ? "critical" : f.at_risk ? "at_risk" : f.watch ? "watch" : "normal");
  const rescues = d.opportunities.filter((o: any) => o.donor_id);
  const rows = tab === "low" ? d.alerts : d.expiring;
  const shown = all ? rows : rows.slice(0, 6);

  return (
    <>
      <div className="kpis">
        <div className="card kpi"><div className="value" style={{ color: "var(--crit)" }}>{k.critical}</div>
          <div className="label">items will run out before the next delivery</div></div>
        <div className="card kpi"><div className="value">{ngn(k.expiry_value_at_risk)}</div>
          <div className="label">of medicine will expire before it can be used</div></div>
        <div className="card kpi"><div className="value" style={{ color: "var(--brand)" }}>{rescues.length}</div>
          <div className="label">transfers ready to fix this</div></div>
      </div>

      <div className="grid g-main">
        <div className="card" style={{ display: "flex", flexDirection: "column" }}>
          <div className="card-h"><h2>What to do now</h2><span className="sub">most urgent first</span></div>
          <div className="opps">
            {d.opportunities.length === 0 && <Empty>Nothing needs action right now.</Empty>}
            {d.opportunities.map((o: any, i: number) => <Action key={i} o={o} />)}
          </div>
        </div>

        <div className="card">
          <div className="card-h"><h2>Map</h2>
            <div className="legend right">
              <span><i style={{ background: STATUS_COLOR.critical }} />running out</span>
              <span><i style={{ background: STATUS_COLOR.at_risk }} />at risk</span>
              <span><i style={{ background: STATUS_COLOR.watch }} />watch</span>
              <span><i style={{ background: STATUS_COLOR.normal }} />fine</span>
            </div>
          </div>
          <MapContainer center={[6.53, 3.45]} zoom={11} className="map" scrollWheelZoom={false}>
            <TileLayer attribution='&copy; OpenStreetMap contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
            {rescues.map((o: any, i: number) => (
              <Polyline key={i} positions={[[fac[o.donor_id].lat, fac[o.donor_id].lon], [fac[o.recipient_id].lat, fac[o.recipient_id].lon]]}
                pathOptions={{ color: "#0b6e5a", weight: 3, dashArray: "6 6" }}>
                <Tooltip sticky>{o.resource}: {o.offer} from {o.donor}</Tooltip>
              </Polyline>
            ))}
            {d.facilities.map((f: any) => (
              <CircleMarker key={f.id} center={[f.lat, f.lon]} radius={f.kind === "phc" ? 8 : f.kind === "private" ? 10 : 12}
                pathOptions={{ color: "#fff", weight: 2, fillColor: STATUS_COLOR[worst(f)], fillOpacity: .95 }}>
                <Tooltip direction="top"><b>{f.name}</b><br />{f.critical} running out · {f.at_risk} at risk</Tooltip>
              </CircleMarker>
            ))}
          </MapContainer>
        </div>
      </div>

      <div className="card">
        <div className="card-h">
          <div className="tabs">
            <button className={tab === "low" ? "on" : ""} onClick={() => { setTab("low"); setAll(false); }}>Running low <span className="muted">{d.alerts.length}</span></button>
            <button className={tab === "exp" ? "on" : ""} onClick={() => { setTab("exp"); setAll(false); }}>Will expire unused <span className="muted">{d.expiring.length}</span></button>
          </div>
        </div>
        <table className="t">
          <thead>{tab === "low"
            ? <tr><th>Facility</th><th>Item</th><th>Status</th><th className="num">Days left</th><th /></tr>
            : <tr><th>Facility</th><th>Item</th><th className="num">Units</th><th className="num">Value</th><th>Expires</th></tr>}</thead>
          <tbody>
            {shown.map((r: any, i: number) => tab === "low" ? (
              <tr key={i}><td>{r.facility}</td><td>{r.resource}</td><td><Status s={r.status} /></td>
                <td className="num mono">{r.days_of_stock ?? "—"}</td>
                <td className="num"><button className="btn sm" onClick={() => openMatch({ recipient: r.facility_id, resource: r.resource_id })}>Find supply</button></td></tr>
            ) : (
              <tr key={i}><td>{r.facility}</td><td>{r.resource}</td><td className="num mono">{fmt(r.expiry_at_risk)}</td>
                <td className="num mono">{ngn(r.expiry_at_risk_value)}</td><td className="mono small">{r.first_risk_expiry}</td></tr>
            ))}
          </tbody>
        </table>
        {rows.length === 0 && <Empty>Nothing here.</Empty>}
        {rows.length > 6 && <div className="card-f"><button className="btn sm" onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${rows.length}`}</button></div>}
      </div>
      <p className="tiny muted">Other facilities see only whether you have stock, never exact quantities.</p>
    </>
  );
}
