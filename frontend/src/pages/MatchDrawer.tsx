import { useEffect, useState } from "react";
import { api, fmt, PRESETS, setIdentity } from "../api";
import { useApp } from "../ctx";
import { Empty } from "../ui";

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

function Why({ c }: { c: any }) {
  return (
    <details className="why">
      <summary>All {c.checks.length} safety checks passed · score {c.score} · details</summary>
      <div className="row wrap small muted" style={{ gap: 14, margin: "8px 0" }}>
        {Object.entries(c.score_parts).map(([k, v]: any) => (
          <span key={k} style={{ minWidth: 110 }}>{k} <span className="mono">{Math.round(v * 100)}%</span>
            <div className="bar" style={{ marginTop: 3 }}><i style={{ width: `${v * 100}%`, background: "var(--brand)" }} /></div></span>
        ))}
      </div>
      <Checks checks={c.checks} />
    </details>
  );
}

export default function MatchDrawer() {
  const { match, openMatch, who, setWho, toast, go, refresh } = useApp();
  const [d, setD] = useState<any>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!match) return;
    setD(null);
    api(`/api/match?recipient=${match.recipient}&resource=${match.resource}${match.qty ? `&qty=${match.qty}` : ""}`)
      .then(setD).catch((e) => toast(e.message, true));
  }, [match, toast]);

  if (!match) return null;
  const canRequest = ["storekeeper", "pharmacist"].includes(who.role) && who.facility === match.recipient;
  const recipientPreset = PRESETS.find((p) => p.facility === match.recipient && ["storekeeper", "pharmacist"].includes(p.role));
  const btnLabel = canRequest ? "Request transfer" : recipientPreset ? `Request as ${recipientPreset.label.split("·")[0].trim()}` : "Recipient login required";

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

  const [best, ...others] = d?.eligible || [];
  const unit = d?.resource.unit;

  return (
    <div className="drawer-bg" onClick={() => openMatch(null)}>
      <div className="drawer" onClick={(e) => e.stopPropagation()}>
        <div className="drawer-h">
          <div>
            <div className="b" style={{ fontSize: 16 }}>{d ? `${d.resource.name} for ${d.recipient.facility}` : "Finding supply…"}</div>
            {d && <div className="small muted">
              {fmt(d.recipient.usable)} left, about {d.recipient.days_of_stock} days. Needs {fmt(d.need)} {unit}s to last until the next delivery.
              {d.resource.cold_chain && " Must stay cold (2–8 °C)."}
            </div>}
          </div>
          <button className="btn right" onClick={() => openMatch(null)}>Close</button>
        </div>
        {!d ? <Empty>Checking every facility in the network…</Empty> : (
          <div className="drawer-b">
            {d.escalation && (
              <div className="callout bad">
                <b>{d.resource.controlled ? "Controlled medicine: can't be moved between facilities." : "No facility nearby can safely spare this."}</b> {d.escalation.message}
              </div>
            )}
            {d.plan.length > 0 && (
              <div className="callout good">
                <b>Recommended:</b> {d.plan.map((p: any) => `${fmt(p.qty)} from ${p.facility}`).join(" + ")}. That covers {fmt(d.covered)} of the {fmt(d.need)} needed.
              </div>
            )}

            {best && (
              <div className="cand best">
                <div className="row wrap">
                  <div>
                    <div className="b" style={{ fontSize: 16 }}>{best.facility}</div>
                    <div className="small muted">{best.km} km · about {best.travel_min} min away</div>
                  </div>
                  <span className="pill ok right">Best match</span>
                </div>
                <div className="row wrap" style={{ gap: 6 }}>
                  {best.reason_type === "expiry_rescue" && <span className="pill ok">{best.rescue_units} of these would expire there unused</span>}
                  {d.resource.cold_chain && <span className="pill info">Cold storage at both ends</span>}
                  {best.needs_verification && <span className="pill watch">Donor must re-count first</span>}
                </div>
                <div className="row">
                  <span>Can send <b className="mono">{fmt(best.offer)}</b> {unit}s</span>
                  <button className="btn primary right" disabled={busy || (!canRequest && !recipientPreset)} onClick={() => request(best)}>{btnLabel}</button>
                </div>
                <Why c={best} />
              </div>
            )}

            {others.length > 0 && <>
              <div className="b small muted">Other options</div>
              {others.map((c: any) => (
                <div className="cand" key={c.facility_id}>
                  <div className="row wrap">
                    <div><div className="b">{c.facility}</div><div className="small muted">{c.km} km · {c.travel_min} min · can send {fmt(c.offer)}</div></div>
                    <button className="btn right" disabled={busy || (!canRequest && !recipientPreset)} onClick={() => request(c)}>Request</button>
                  </div>
                  <Why c={c} />
                </div>
              ))}
            </>}

            {d.rejected.length > 0 && (
              <details className="why rejlist">
                <summary>{d.rejected.length} facilities ruled out, and why</summary>
                {d.rejected.map((c: any) => (
                  <div className="rej-row" key={c.facility_id}>
                    <b>{c.facility}</b> <span className="pill critical">{c.failed_check}</span>
                    <div className="small muted">{c.reason}</div>
                  </div>
                ))}
              </details>
            )}
            <div className="tiny muted">Safety checks always come first. A facility that fails one is never suggested, however good its score.</div>
          </div>
        )}
      </div>
    </div>
  );
}
