import { PRESETS } from "./api";
import { useApp } from "./ctx";
import Capture from "./pages/Capture";
import Home from "./pages/Home";
import Impact from "./pages/Impact";
import Ledger from "./pages/Ledger";
import MatchDrawer from "./pages/MatchDrawer";
import Network from "./pages/Network";
import Store from "./pages/Store";
import Transfers from "./pages/Transfers";
import { Icon, Logo } from "./ui";

const PAGES: { id: string; label: string; icon: string; sub: string }[] = [
  { id: "network", label: "Overview", icon: "map", sub: "What's running out across Lagos, and who can help." },
  { id: "store", label: "My stock", icon: "box", sub: "What your store has, and how long it will last." },
  { id: "capture", label: "Quick update", icon: "chat", sub: "Text or photograph a stock change. You check it before it's saved." },
  { id: "transfers", label: "Transfers", icon: "swap", sub: "Stock moving between facilities, step by step." },
  { id: "impact", label: "Impact", icon: "trend", sub: "What changes when facilities share stock." },
  { id: "ledger", label: "Audit", icon: "shield", sub: "Proof that every unit is accounted for." },
];

export default function App() {
  const { page, go, who, setWho, offline, setOffline, queue, match } = useApp();
  if (page === "home") return <Home />;
  const cur = PAGES.find((p) => p.id === page) || PAGES[0];
  return (
    <div className="shell">
      <header className="appbar">
        <button className="brand" onClick={() => go("home")} title="Back to the StockBridge homepage"><Logo /><span>StockBridge</span></button>
        <nav className="tabs-nav" aria-label="Sections">
          {PAGES.map((p) => (
            <button key={p.id} className={"nav" + (p.id === cur.id ? " on" : "")} onClick={() => go(p.id)}>
              <Icon name={p.icon} />{p.label}
              {p.id === "transfers" && queue.length > 0 && <span className="badge">{queue.length}</span>}
            </button>
          ))}
        </nav>
        <div className="appbar-r">
          <button className={"net" + (offline ? " off" : "")} onClick={() => setOffline(!offline)}
            title="Simulate losing connectivity. Actions queue on the device and sync exactly once.">
            <span className="dot" />{offline ? `Offline · ${queue.length} queued` : "Online"}
          </button>
          <label className="who">
            <span className="who-l">Viewing as</span>
            <select value={who.key} onChange={(e) => setWho(e.target.value)} aria-label="Acting as">
              {PRESETS.map((p) => <option key={p.key} value={p.key}>{p.label}</option>)}
            </select>
          </label>
        </div>
      </header>
      <main className="main">
        <div className="page-head">
          <h1>{cur.label}</h1>
          <p>{cur.sub}</p>
        </div>
        <div className="content">
          {cur.id === "network" && <Network />}
          {cur.id === "store" && <Store />}
          {cur.id === "capture" && <Capture />}
          {cur.id === "transfers" && <Transfers />}
          {cur.id === "impact" && <Impact />}
          {cur.id === "ledger" && <Ledger />}
        </div>
        <footer className="app-foot">Demo data: 12 fictional Lagos facilities. <button className="link" onClick={() => go("home")}>About StockBridge</button></footer>
      </main>
      {match && <MatchDrawer />}
    </div>
  );
}
