import { useEffect, useState } from "react";
import { api, fmt, PRESETS, setIdentity } from "../api";
import { useApp } from "../ctx";
import { Confidence, Empty, Status } from "../ui";

function Checks({ checks }: { checks: any[] }) {
  return (
    <div>
      {checks.map((c, i) => (
        <div className="check" key={i}>
          <span className={"ic " + (!c.passed ? "fail" : c.severity === "warn" ? "warn" : "pass")}>{!c.passed ? "✕" : c.severity === "warn" ? "!" : "✓"}</span>
          <span><b>{c.name}.</b> <span className="muted">{c.detail}</span></span>
        </div>
      ))}
    </div>
  );
}

export default function MatchDrawer() {
  const { match, openMatch, who, setWho, toast, go, refresh } = useApp();
  const [d, setD] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [showRej, setShowRej] = useState(true);

  useEffect(() => {
    if (!match) return;
    setD(null);
    api(`/api/match?recipient=${match.recipient}&resource=${match.resource}${match.qty ? `&qty=${match.qty}` : ""}`)
      .then(setD).catch((e) => toast(e.message, true));
  }, [match, toast]);

  if (!match) return null;
  const canRequest = ["storekeeper", "pharmacist"].includes(who.role) && who.facility === match.recipient;
  const recipientPreset = PRESETS.find((p) => p.facility === match.recipient && ["storekeeper", "pharmacist"].includes(p.role));

  const request = async (c: any) => {
    setBusy(true);
    try {
      if (!canRequest && recipientPreset) { setIdentity(recipientPreset); setWho(recipientPreset.key); }
      const t = await api("/api/transfers", { body: { recipient_id: match.recipient, donor_id: c.facility_id, resource_id: match.resource, qty: c.offer } });
      toast(`${t.id} requested from ${c.facility}. The donor pharmacist must verify and approve.`);
      openMatch(null);
      refresh();
      go("transfers");
    } catch (e: any) {
      toast(e.message, true);
    } finally { setBusy(false); }
  };

  return (
    <div className="drawer-bg" onClick={() => openMatch(null)}>
      <div className="drawer" onClick={(e) => e.stopPropagation()}>
        <div className="drawer-h">
          <div>
            <div className="b">Find supply{d ? ` · ${d.resource.name}` : ""}</div>
            <div className="small muted">Eligibility first, ranking second. A high score never overrides a failed safety check.</div>
          </div>
          <button className="btn right" onClick={() => openMatch(null)}>Close</button>
        </div>
        {!d ? <Empty>Matching across the network…</Empty> : (
          <div className="drawer-b">
            <div className="card card-b row wrap" style={{ gap: 18 }}>
              <div><div className="tiny muted">Recipient</div><div className="b">{d.recipient.facility}</div></div>
              <div><div className="tiny muted">Status</div><Status s={d.recipient.status} /></div>
              <div><div className="tiny muted">On hand</div><div className="mono b">{fmt(d.recipient.usable)}</div></div>
              <div><div className="tiny muted">Demand / day</div><div className="mono b">{d.recipient.daily_demand}</div></div>
              <div><div className="tiny muted">Days left</div><div className="mono b">{d.recipient.days_of_stock}</div></div>
              <div><div className="tiny muted">Needed to bridge to resupply</div><div className="mono b">{fmt(d.need)} {d.resource.unit}s</div></div>
              {d.resource.cold_chain && <span className="pill info">Cold chain item</span>}
              {d.resource.controlled && <span className="pill critical">NAFDAC-controlled</span>}
            </div>

            {d.escalation && (
              <div className="callout bad">
                <b>The network cannot cover this.</b> {d.escalation.message}
                <div className="small" style={{ marginTop: 6 }}>Affected: {d.escalation.facilities_affected.join(", ")}</div>
              </div>
            )}
            {d.plan.length > 0 && (
              <div className="callout good">
                <b>Plan:</b> {d.plan.map((p: any) => `${p.qty} from ${p.facility}`).join(" + ")} covers {fmt(d.covered)} of {fmt(d.need)} needed.
              </div>
            )}

            <div className="b">Eligible donors ({d.eligible.length})</div>
            {d.eligible.length === 0 && <div className="muted small">No facility passes every safety check.</div>}
            {d.eligible.map((c: any, i: number) => (
              <div className={"cand" + (i === 0 ? " best" : "")} key={c.facility_id + c.resource_id}>
                <div className="row wrap">
                  <div>
                    <div className="b">{c.facility} {i === 0 && <span className="pill ok" style={{ marginLeft: 6 }}>Best match</span>}
                      {c.reason_type === "expiry_rescue" && <span className="pill ok" style={{ marginLeft: 6 }}>Rescues {c.rescue_units} expiring units</span>}</div>
                    <div className="small muted">{c.kind} · {c.km} km · ~{c.travel_min} min · shares {c.transferable_band} units · <Confidence v={c.confidence} /></div>
                  </div>
                  <div className="right" style={{ textAlign: "right" }}>
                    <div className="score">{c.score}</div><div className="tiny muted">match score</div>
                  </div>
                </div>
                <div className="row wrap small muted" style={{ gap: 14 }}>
                  {Object.entries(c.score_parts).map(([k, v]: any) => (
                    <span key={k} style={{ minWidth: 120 }}>{k} <span className="mono">{Math.round(v * 100)}%</span>
                      <div className="bar" style={{ marginTop: 3 }}><i style={{ width: `${v * 100}%`, background: "var(--brand)" }} /></div></span>
                  ))}
                </div>
                <Checks checks={c.checks} />
                <div className="row">
                  <span className="small">Offer: <b className="mono">{fmt(c.offer)}</b> {d.resource.unit}s</span>
                  {c.needs_verification && <span className="pill watch">Donor must re-count on approval</span>}
                  <button className="btn primary right" disabled={busy || (!canRequest && !recipientPreset)} onClick={() => request(c)}>
                    {canRequest ? "Request transfer" : recipientPreset ? `Request as ${recipientPreset.label.split("·")[0].trim()}` : "Recipient login required"}
                  </button>
                </div>
              </div>
            ))}

            <div className="row"><div className="b">Not eligible ({d.rejected.length})</div>
              <button className="btn sm right" onClick={() => setShowRej(!showRej)}>{showRej ? "Hide" : "Show"} reasons</button></div>
            {showRej && d.rejected.map((c: any) => (
              <div className="cand rej" key={c.facility_id + c.resource_id}>
                <div className="row wrap">
                  <div className="b">{c.facility}</div>
                  <span className="pill critical">{c.failed_check}</span>
                  <span className="small muted right">{c.km} km · ~{c.travel_min} min</span>
                </div>
                <div className="small">{c.reason}</div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
