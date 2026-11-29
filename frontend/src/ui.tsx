import { STATUS_COLOR, STATUS_LABEL } from "./api";

export const Status = ({ s }: { s: string }) => <span className={`pill ${s}`}>{STATUS_LABEL[s] || s}</span>;

export function Confidence({ v, days }: { v: number; days?: number }) {
  const cls = v >= 0.5 ? "ok" : v >= 0.2 ? "watch" : "critical";
  const label = v >= 0.5 ? "Fresh" : v >= 0.2 ? "Verify" : "Stale";
  return (
    <span className={`pill ${cls}`} title={`Data confidence ${(v * 100).toFixed(0)}% — halves every 7 days since the last physical count`}>
      {label}{days !== undefined ? ` · ${days < 1 ? "today" : `${Math.round(days)}d`}` : ""}
    </span>
  );
}

export function DosBar({ dos, replenish, status }: { dos: number; replenish: number; status: string }) {
  const max = Math.max(replenish * 2, 30);
  const w = Math.min(100, (dos / max) * 100);
  const mark = Math.min(100, (replenish / max) * 100);
  return (
    <div style={{ position: "relative" }} title={`${dos} days of stock · resupply in ${replenish} days`}>
      <div className="bar"><i style={{ width: `${w}%`, background: STATUS_COLOR[status] }} /></div>
      <div style={{ position: "absolute", left: `${mark}%`, top: -3, height: 12, width: 2, background: "#14201c", opacity: .5 }} />
    </div>
  );
}

const FLOW = ["REQUESTED", "APPROVED", "RESERVED", "DISPATCHED", "RECEIVED", "COMPLETED"];
export function Stepper({ history, status }: { history: { status: string }[]; status: string }) {
  const seen = new Set(history.map((h) => h.status));
  const bad = ["REJECTED", "CANCELLED", "DISPUTED"].includes(status);
  return (
    <div className="steps">
      {FLOW.map((s, i) => {
        const done = seen.has(s) || (s === "COMPLETED" && status === "DISPUTED" && false);
        const isBad = bad && i === FLOW.findIndex((x) => !seen.has(x));
        return (
          <div key={s} className="row" style={{ gap: 0 }}>
            {i > 0 && <div className={"step-line" + (done ? " done" : "")} />}
            <div className={"step" + (done ? " done" : isBad ? " bad" : i === FLOW.findIndex((x) => !seen.has(x)) ? " cur" : "")}>
              <span className="n">{done ? "✓" : isBad ? "!" : i + 1}</span>
              {isBad ? status : s.charAt(0) + s.slice(1).toLowerCase()}
            </div>
          </div>
        );
      })}
    </div>
  );
}

export const Empty = ({ children }: { children: React.ReactNode }) => <div className="empty">{children}</div>;
