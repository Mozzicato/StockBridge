import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { useApp } from "../ctx";
import { Empty } from "../ui";

type Msg = { from: "me" | "bot"; text?: string; img?: string; at: string };
const SAMPLES = [
  "Gave labour ward 20 oxy amp this morning. Maternity ask for mag sulphate 10 but we no get.",
  "We don collect 3 cartons coartem from supplier, 40 packs each, batch AL2291 exp 2027-03-31",
  "2 bags normal saline burst for store. Count of gloves na 6 boxes remain.",
];
const TYPES = ["RECEIPT", "ISSUE", "DAMAGE", "EXPIRED", "COUNT", "UNMET"];
const now = () => new Date().toTimeString().slice(0, 5);

export default function Capture() {
  const { who, setWho, meta, toast, refresh } = useApp();
  const [msgs, setMsgs] = useState<Msg[]>([{ from: "bot", at: now(),
    text: "Hi! Send stock updates the way you'd text a colleague, or snap a photo of a bin card or delivery note. I'll turn it into draft entries for you to check. Nothing changes your stock until you confirm." }]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [draft, setDraft] = useState<any>(null);
  const [txs, setTxs] = useState<any[]>([]);
  const body = useRef<HTMLDivElement>(null);
  const file = useRef<HTMLInputElement>(null);
  const fac = who.facility;
  const canCapture = fac && ["storekeeper", "pharmacist"].includes(who.role);

  useEffect(() => { body.current?.scrollTo(0, body.current.scrollHeight); }, [msgs, busy]);

  const handle = (d: any) => {
    setDraft(d);
    setTxs(d.extracted.transactions.map((t: any) => ({ ...t })));
    const engine = d.engine === "rules" ? "\n\n(rule-based parser — AI key not configured)" : "";
    setMsgs((m) => [...m, { from: "bot", at: now(), text: (d.extracted.reply || "Drafts ready for review.") + engine }]);
  };

  const send = async (t = text) => {
    if (!t.trim() || !fac) return;
    setMsgs((m) => [...m, { from: "me", text: t, at: now() }]);
    setText("");
    setBusy(true);
    try { handle(await api("/api/capture/text", { body: { facility_id: fac, text: t } })); }
    catch (e: any) { toast(e.message, true); }
    finally { setBusy(false); }
  };

  const sendPhoto = async (blob: Blob, name: string) => {
    if (!fac) return;
    setMsgs((m) => [...m, { from: "me", img: URL.createObjectURL(blob), text: "Bin card photo", at: now() }]);
    setBusy(true);
    const form = new FormData();
    form.append("facility_id", fac);
    form.append("caption", "Bin card / delivery note");
    form.append("file", blob, name);
    try { handle(await api("/api/capture/photo", { form })); }
    catch (e: any) { toast(e.message, true); setMsgs((m) => [...m, { from: "bot", at: now(), text: "I couldn't read that photo: " + e.message }]); }
    finally { setBusy(false); }
  };

  const sample = async () => {
    const r = await fetch("/sample-bincard.png");
    sendPhoto(await r.blob(), "sample-bincard.png");
  };

  const confirm = async () => {
    setBusy(true);
    try {
      const r = await api(`/api/capture/${draft.id}/confirm`, { body: { transactions: txs } });
      const ok = r.results.filter((x: any) => x.status === "ok").length;
      const errs = r.results.filter((x: any) => x.status === "error" || x.status === "skipped");
      setMsgs((m) => [...m, { from: "bot", at: now(), text: `✓ ${ok} entr${ok === 1 ? "y" : "ies"} written to the ledger.` +
        (errs.length ? `\n${errs.length} need attention: ${errs.map((e: any) => e.detail).join("; ")}` : "") }]);
      if (!errs.length) { setDraft(null); setTxs([]); }
      refresh();
    } catch (e: any) { toast(e.message, true); }
    finally { setBusy(false); }
  };

  const upd = (i: number, k: string, v: any) => setTxs((a) => a.map((t, j) => (j === i ? { ...t, [k]: v, uncertain_fields: t.uncertain_fields.filter((f: string) => f !== k) } : t)));
  // batch/expiry only matter for receipts; department only for issues and unmet requests
  const relevant = (t: any, k: string) =>
    (k !== "batch_no" && k !== "expiry_date") || t.type === "RECEIPT" ? (k !== "department" || ["ISSUE", "UNMET"].includes(t.type)) : false;
  const unc = (t: any, k: string) => (t.uncertain_fields.includes(k) && relevant(t, k) ? "unc" : "");

  if (!canCapture) {
    return (
      <div className="card card-b col" style={{ alignItems: "flex-start" }}>
        <div className="b">Capture is for store staff.</div>
        <div className="muted">Switch to a facility storekeeper to send WhatsApp-style updates and bin-card photos.</div>
        <button className="btn primary" onClick={() => setWho("sur-sk")}>Act as Surulere storekeeper</button>
      </div>
    );
  }

  return (
    <div className="grid g2">
      <div className="chat">
        <div className="chat-h"><div className="av">SB</div><div><div className="b">StockBridge</div><div className="tiny" style={{ opacity: .8 }}>{busy ? "typing…" : `AI assistant · ${meta?.ai ? "Claude Haiku 5.5" : "rules mode"}`}</div></div></div>
        <div className="chat-body" ref={body}>
          {msgs.map((m, i) => (
            <div key={i} className={"bub " + m.from}>
              {m.img && <img src={m.img} alt="Uploaded bin card" />}
              {m.text}
              <div className="meta">{m.at}{m.from === "me" ? " ✓✓" : ""}</div>
            </div>
          ))}
          {busy && <div className="bub bot muted">Reading…</div>}
        </div>
        <div className="chips">
          {SAMPLES.map((s) => <button key={s} className="chip" onClick={() => send(s)} disabled={busy}>{s.slice(0, 38)}…</button>)}
          <button className="chip" onClick={sample} disabled={busy}>📷 Sample bin card photo</button>
        </div>
        <div className="chat-in">
          <button className="btn" onClick={() => file.current?.click()} title="Send a photo" aria-label="Send a photo">📷</button>
          <input ref={file} type="file" accept="image/*" capture="environment" hidden
            onChange={(e) => { const f = e.target.files?.[0]; if (f) sendPhoto(f, f.name); e.target.value = ""; }} />
          <textarea value={text} onChange={(e) => setText(e.target.value)} placeholder="Type a stock update…"
            onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }} />
          <button className="btn primary" onClick={() => send()} disabled={busy}>Send</button>
        </div>
      </div>

      <div className="card">
        <div className="card-h"><h2>Drafts to confirm</h2><span className="sub">AI suggests. A person decides.</span></div>
        <div className="card-b col" style={{ gap: 10 }}>
          {!draft && <Empty>Send a message or photo. Extracted entries appear here for review. Amber fields are ones the AI was unsure about.</Empty>}
          {draft && <>
            {draft.extracted.notes && <div className="callout small">{draft.extracted.notes}</div>}
            {txs.map((t, i) => (
              <div className="draft" key={i}>
                <label className="f">Type<select className="input" value={t.type} onChange={(e) => upd(i, "type", e.target.value)}>{TYPES.map((x) => <option key={x}>{x}</option>)}</select></label>
                <label className={"f " + unc(t, "resource_id")}>Item<select className="input" value={t.resource_id} onChange={(e) => upd(i, "resource_id", e.target.value)}>
                  <option value="UNKNOWN">— not recognised —</option>{meta?.resources.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}</select></label>
                <label className={"f " + unc(t, "quantity")}>Qty<input className="input mono" value={t.quantity} onChange={(e) => upd(i, "quantity", parseInt(e.target.value || "0", 10))} /></label>
                <div className="wide">
                  <label className={"f " + unc(t, "batch_no")}>Batch<input className="input mono" value={t.batch_no} onChange={(e) => upd(i, "batch_no", e.target.value)} /></label>
                  <label className={"f " + unc(t, "expiry_date")}>Expiry<input className="input" type="date" value={t.expiry_date} onChange={(e) => upd(i, "expiry_date", e.target.value)} /></label>
                  <label className={"f " + unc(t, "department")}>Department<input className="input" value={t.department} onChange={(e) => upd(i, "department", e.target.value)} /></label>
                  <label className={"f " + unc(t, "occurred_on")}>Date<input className="input" type="date" value={t.occurred_on} onChange={(e) => upd(i, "occurred_on", e.target.value)} /></label>
                </div>
                <div className="tiny muted" style={{ gridColumn: "1 / -1" }}>“{t.item_text}” · confidence {Math.round(t.confidence * 100)}%
                  <button className="btn sm danger" style={{ marginLeft: 8 }} onClick={() => setTxs((a) => a.filter((_, j) => j !== i))}>Remove</button></div>
              </div>
            ))}
            <div className="row">
              <span className="tiny muted">Receipts need a batch and expiry. Confirmed entries are written with source “{draft.channel}”.</span>
              <button className="btn primary right" onClick={confirm} disabled={busy || txs.length === 0}>Confirm {txs.length} entr{txs.length === 1 ? "y" : "ies"}</button>
            </div>
          </>}
        </div>
      </div>
    </div>
  );
}
