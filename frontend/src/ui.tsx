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

const PATHS: Record<string, string> = {
  map: "M9 4 3 6.5v13.5l6-2.5 6 2.5 6-2.5V4l-6 2.5L9 4Zm0 0v13.5m6-11V20",
  box: "M21 8 12 3 3 8v8l9 5 9-5V8Zm-18 0 9 5 9-5M12 13v8",
  chat: "M4 5h16v11H9l-5 4V5Z M8 9.5h8 M8 12.5h5",
  swap: "M7 7h13l-4-4 M17 17H4l4 4",
  trend: "M3 17l6-6 4 4 8-8 M15 7h6v6",
  shield: "M12 3 4 6v6c0 4.5 3.4 8.3 8 9 4.6-.7 8-4.5 8-9V6l-8-3Z M8.5 12l2.5 2.5 4.5-5",
  arrow: "M5 12h14 M13 6l6 6-6 6",
  check: "M5 12.5 10 17.5 19 7",
  camera: "M4 8h3l2-3h6l2 3h3v11H4V8Z M12 16.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Z",
  lock: "M6 11h12v9H6v-9Z M8.5 11V8a3.5 3.5 0 0 1 7 0v3",
  snow: "M12 3v18 M4.2 7.5l15.6 9 M4.2 16.5l15.6-9",
  wifi: "M3 9a13 13 0 0 1 18 0 M6.5 12.5a8 8 0 0 1 11 0 M10 16a3 3 0 0 1 4 0 M12 19.5h.01",
  play: "M8 5v14l11-7L8 5Z",
};
export function Icon({ name, size = 16 }: { name: string; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden className="icon">
      <path d={PATHS[name]} />
    </svg>
  );
}
export const Logo = ({ size = 28 }: { size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden><rect width="32" height="32" rx="8" fill="#0b5c4b" /><path d="M6 21c4-8 16-8 20 0" stroke="#fff" strokeWidth="2.6" fill="none" strokeLinecap="round" /><path d="M9 21v-4M16 21v-6M23 21v-4" stroke="#e9c46a" strokeWidth="2.2" strokeLinecap="round" /></svg>
);
