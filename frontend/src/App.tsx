import { PRESETS } from "./api";
import { useApp } from "./ctx";
import Capture from "./pages/Capture";
import Impact from "./pages/Impact";
import Ledger from "./pages/Ledger";
import MatchDrawer from "./pages/MatchDrawer";
import Network from "./pages/Network";
import Store from "./pages/Store";
import Transfers from "./pages/Transfers";

const PAGES: { id: string; label: string; icon: string; title: string; sub: string; minor?: boolean }[] = [
  { id: "network", label: "Overview", icon: "◎", title: "Overview", sub: "What's running out across Lagos, and who can help." },
  { id: "store", label: "My stock", icon: "▦", title: "My stock", sub: "What your store has and how long it will last." },
  { id: "capture", label: "Quick update", icon: "✉", title: "Quick update", sub: "Text or photograph a stock change. You check it before it's saved." },
  { id: "transfers", label: "Transfers", icon: "⇄", title: "Transfers", sub: "Stock moving between facilities, step by step." },
  { id: "impact", label: "Impact", icon: "↗", title: "Impact", sub: "What changes when facilities share stock." },
  { id: "ledger", label: "Audit", icon: "≡", title: "Audit", sub: "Proof that every unit is accounted for.", minor: true },
];

export default function App() {
  const { page, go, who, setWho, offline, setOffline, queue, match } = useApp();
  const cur = PAGES.find((p) => p.id === page) || PAGES[0];
  return (
    <div className="shell">
      <aside className="side">
        <div className="logo">
          <svg width="30" height="30" viewBox="0 0 32 32" aria-hidden><rect width="32" height="32" rx="8" fill="#0f8f74" /><path d="M6 21c4-8 16-8 20 0" stroke="#fff" strokeWidth="3" fill="none" /><path d="M9 21v-4M16 21v-6M23 21v-4" stroke="#fff" strokeWidth="2.4" /></svg>
          <div>StockBridge<small>Medical stock that reaches patients</small></div>
        </div>
        {PAGES.map((p) => (
          <button key={p.id} className={"nav" + (p.id === cur.id ? " on" : "") + (p.minor ? " minor" : "")} onClick={() => go(p.id)}>
            <span style={{ width: 16, textAlign: "center" }}>{p.icon}</span>{p.label}
            {p.id === "transfers" && queue.length > 0 && <span className="badge">{queue.length}</span>}
          </button>
        ))}
        <div className="side-foot">
          Demo data: 12 fictional Lagos facilities.
        </div>
      </aside>
      <main className="main">
        <header className="top">
          <div><h1>{cur.title}</h1><div className="small muted">{cur.sub}</div></div>
          <div className="spacer" />
          <button className={"net" + (offline ? " off" : "")} onClick={() => setOffline(!offline)}
            title="Simulate losing connectivity. Actions queue on the device and sync idempotently.">
            <span className="dot" />{offline ? `Offline · ${queue.length} queued` : "Online"}
          </button>
          <div className="who">
            <span className="tiny muted">Demo as</span>
            <select value={who.key} onChange={(e) => setWho(e.target.value)} aria-label="Acting as">
              {PRESETS.map((p) => <option key={p.key} value={p.key}>{p.label}</option>)}
            </select>
          </div>
        </header>
        <div className="content">
          {cur.id === "network" && <Network />}
          {cur.id === "store" && <Store />}
          {cur.id === "capture" && <Capture />}
          {cur.id === "transfers" && <Transfers />}
          {cur.id === "impact" && <Impact />}
          {cur.id === "ledger" && <Ledger />}
        </div>
      </main>
      {match && <MatchDrawer />}
    </div>
  );
}
