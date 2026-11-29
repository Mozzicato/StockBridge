import { useApp } from "../ctx";
import { Icon, Logo } from "../ui";

const REPO = "https://github.com/Mozzicato/StockBridge";

const STEPS = [
  { n: "01", icon: "chat", title: "Record stock the easy way",
    text: "Storekeepers text a stock update the way they would message a colleague, in English or Pidgin, or snap a photo of a paper bin card. AI drafts the entries; a person confirms them." },
  { n: "02", icon: "shield", title: "Find a safe match",
    text: "When an item is running out, StockBridge checks every nearby facility: valid pharmacy licence, enough left for its own patients, cold storage, time to use before expiry, a recent count, travel time." },
  { n: "03", icon: "swap", title: "Move it, with a paper trail",
    text: "The donor's pharmacist approves, the stock is reserved, the cold box is confirmed, and the receiving store signs it in. Every step is recorded, even when the internet drops." },
];

const SAFETY = [
  { icon: "lock", title: "Private by default", text: "Other facilities only see whether you have stock to spare, never your exact quantities." },
  { icon: "snow", title: "Cold chain enforced", text: "Oxytocin and other cold items only move between facilities with verified cold storage, within a safe travel time." },
  { icon: "shield", title: "People decide", text: "StockBridge recommends. Licensed pharmacists approve. Controlled medicines are never moved." },
  { icon: "wifi", title: "Works offline", text: "Actions are saved on the phone and sync exactly once when the connection returns." },
];

const ROLES = [
  { who: "State coordinator", what: "Sees the whole network and the most urgent fixes." },
  { who: "Hospital storekeeper", what: "Records stock, requests a transfer, signs deliveries in." },
  { who: "Donor pharmacist", what: "Verifies the count and approves the release." },
  { who: "Logistics rider", what: "Confirms the cold box and records dispatch." },
];

export default function Home() {
  const { go } = useApp();
  const demo = () => go("network");
  return (
    <div className="home">
      <header className="home-bar">
        <div className="brand"><Logo /><span>StockBridge</span></div>
        <nav className="home-links">
          <a href="#how" onClick={(e) => { e.preventDefault(); document.getElementById("how")?.scrollIntoView({ behavior: "smooth" }); }}>How it works</a>
          <a href="#impact" onClick={(e) => { e.preventDefault(); document.getElementById("impact")?.scrollIntoView({ behavior: "smooth" }); }}>Impact</a>
          <a href={REPO} target="_blank" rel="noreferrer">GitHub</a>
        </nav>
        <button className="btn primary" onClick={demo}>Open the demo</button>
      </header>

      <section className="hero">
        <div className="hero-text">
          <div className="eyebrow">SDG 12 · Health · Lagos, Nigeria</div>
          <h1>The medicine one hospital throws away is the medicine another runs out of.</h1>
          <p className="hero-sub">StockBridge gives hospitals a stock record they can trust, then safely moves medicine that is about to expire to a nearby facility whose patients need it now.</p>
          <div className="row wrap" style={{ gap: 12 }}>
            <button className="btn primary lg" onClick={demo}>Try the live demo <Icon name="arrow" /></button>
            <a className="btn lg" href={`${REPO}/blob/main/docs/StockBridge_demo.mp4`} target="_blank" rel="noreferrer"><Icon name="play" /> Watch the 2-minute video</a>
          </div>
          <p className="tiny muted" style={{ marginTop: 14 }}>No sign-up. The demo runs on 12 fictional Lagos facilities, and you can switch between roles at any time.</p>
        </div>

        <div className="hero-art" aria-label="Example: a rescue between two hospitals">
          <div className="fac-card bad">
            <div className="fac-k">Surulere Maternity Hospital</div>
            <div className="fac-v">2.9 days</div>
            <div className="fac-s">of oxytocin left. Next delivery in 7 days.</div>
          </div>
          <div className="bridge">
            <span className="bridge-line" />
            <span className="bridge-tag"><Icon name="check" size={14} /> 92 ampoules · 24 min · cold box</span>
            <span className="bridge-line" />
          </div>
          <div className="fac-card good">
            <div className="fac-k">Yaba Mainland Medical Centre</div>
            <div className="fac-v">92 ampoules</div>
            <div className="fac-s">expire in 26 days, before Yaba can use them.</div>
          </div>
          <div className="hero-note">Neither knew about the other, until now.</div>
        </div>
      </section>

      <section className="band">
        <div className="stat"><div className="stat-v">35%</div><div className="stat-t">of essential medicines were available and in date, on average, across 3,330 Nigerian health facilities.</div><div className="stat-s">NBS National Health Facility Survey, 2023</div></div>
        <div className="stat"><div className="stat-v">69.5%</div><div className="stat-t">of surveyed pharmacists often face stockouts of vital medicines, most of them in hospitals.</div><div className="stat-s">Pharmacist survey, FCT</div></div>
        <div className="stat"><div className="stat-v">~20,000</div><div className="stat-t">primary health centres still keep stock records on paper, so no one can see what's on the shelf.</div><div className="stat-s">VillageReach, 2026</div></div>
      </section>

      <section className="sec" id="how">
        <div className="sec-head"><div className="eyebrow">How it works</div><h2>Three steps, built around how stores already work</h2></div>
        <div className="steps3">
          {STEPS.map((s) => (
            <div className="step3" key={s.n}>
              <div className="row"><span className="step-n">{s.n}</span><span className="step-ic"><Icon name={s.icon} size={20} /></span></div>
              <h3>{s.title}</h3>
              <p>{s.text}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="sec alt">
        <div className="sec-head"><div className="eyebrow">Safety first</div><h2>A high score never overrides a failed safety check</h2></div>
        <div className="grid4">
          {SAFETY.map((s) => (
            <div className="feat" key={s.title}><span className="step-ic"><Icon name={s.icon} size={20} /></span><h3>{s.title}</h3><p>{s.text}</p></div>
          ))}
        </div>
      </section>

      <section className="sec" id="impact">
        <div className="sec-head"><div className="eyebrow">Impact</div><h2>What changes when facilities share</h2>
          <p className="muted">We replayed the same 12-facility network for 90 days, twice, with identical demand and delivery delays: once with each facility on its own, once with StockBridge. These are the averages over 10 runs.</p></div>
        <div className="grid4">
          <div className="imp"><div className="imp-v">−29%</div><div className="imp-t">days without stock</div></div>
          <div className="imp"><div className="imp-v">−33%</div><div className="imp-t">patients' needs left unmet</div></div>
          <div className="imp"><div className="imp-v">−73%</div><div className="imp-t">medicine value lost to expiry</div></div>
          <div className="imp"><div className="imp-v">₦8.8M</div><div className="imp-t">emergency buying avoided per quarter</div></div>
        </div>
        <p className="tiny muted" style={{ marginTop: 14 }}>Simulated results, not a field trial. We also report the trade-off: courier runs raise transport emissions by about a third, so transfers are grouped into scheduled runs.</p>
      </section>

      <section className="sec alt">
        <div className="sec-head"><div className="eyebrow">Try it</div><h2>Play every role in the demo</h2>
          <p className="muted">Use "Viewing as" at the top of the app to switch roles. Start on the Overview, then click <b>Review match</b> on the oxytocin card.</p></div>
        <div className="grid4">
          {ROLES.map((r) => <div className="role" key={r.who}><b>{r.who}</b><p>{r.what}</p></div>)}
        </div>
        <div style={{ textAlign: "center", marginTop: 32 }}>
          <button className="btn primary lg" onClick={demo}>Open the demo <Icon name="arrow" /></button>
        </div>
      </section>

      <footer className="home-foot">
        <div className="brand"><Logo size={22} /><span>StockBridge</span></div>
        <span>Built by Afrihackers (Salaudeen Mubarak, Ayinde Wisdom, Aliyu Muqodeem) for the 10Alytics Global Hackathon 2026 · SDG 12</span>
        <a href={REPO} target="_blank" rel="noreferrer">Source code</a>
      </footer>
    </div>
  );
}
