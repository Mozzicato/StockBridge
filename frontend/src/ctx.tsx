import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, Identity, loadQueue, newKey, PRESETS, QueuedOp, replay, saveQueue, setIdentity } from "./api";

export type Meta = {
  facilities: { id: string; name: string; kind: string; area: string; lat: number; lon: number; cold_chain: boolean }[];
  resources: { id: string; name: string; unit: string; category: string; cold_chain: boolean; unit_cost_ngn: number; critical: boolean }[];
  ai: boolean;
};

type MatchReq = { recipient: string; resource: string; qty?: number } | null;

type Ctx = {
  who: Identity; setWho: (key: string) => void;
  offline: boolean; setOffline: (v: boolean) => void;
  queue: QueuedOp[]; enqueue: (q: Omit<QueuedOp, "identity">) => void;
  toast: (msg: string, err?: boolean) => void;
  tick: number; refresh: () => void;
  meta: Meta | null;
  match: MatchReq; openMatch: (m: MatchReq) => void;
  page: string; go: (p: string) => void;
  submitOp: (kind: string, op: Record<string, unknown>, label: string) => Promise<boolean>;
  fname: (id: string | null | undefined) => string;
};

const C = createContext<Ctx>(null as unknown as Ctx);
export const useApp = () => useContext(C);

export function AppProvider({ children }: { children: ReactNode }) {
  const [who, setWhoState] = useState<Identity>(PRESETS[0]);
  const [offline, setOfflineState] = useState(false);
  const [queue, setQueue] = useState<QueuedOp[]>(loadQueue());
  const [msg, setMsg] = useState<{ text: string; err: boolean } | null>(null);
  const [tick, setTick] = useState(0);
  const [meta, setMeta] = useState<Meta | null>(null);
  const [match, openMatch] = useState<MatchReq>(null);
  const fromHash = () => window.location.hash.replace(/^#\/?/, "") || "home";
  const [page, setPage] = useState(fromHash);
  useEffect(() => {
    const on = () => { setPage(fromHash()); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);

  const toast = useCallback((text: string, err = false) => {
    setMsg({ text, err });
    window.setTimeout(() => setMsg(null), err ? 6000 : 3800);
  }, []);
  const refresh = useCallback(() => setTick((t) => t + 1), []);
  const go = useCallback((p: string) => {
    window.location.hash = p === "home" ? "" : p;
    setPage(p);
    window.scrollTo(0, 0);
  }, []);

  useEffect(() => { api<Meta>("/api/meta").then(setMeta).catch(() => toast("Backend not reachable", true)); }, [toast]);

  const setWho = (key: string) => {
    const p = PRESETS.find((x) => x.key === key)!;
    setIdentity(p);
    setWhoState(p);
    refresh();
  };

  const enqueue = (q: Omit<QueuedOp, "identity">) => {
    const next = [...queue, { ...q, identity: who }];
    setQueue(next);
    saveQueue(next);
  };

  const setOffline = async (v: boolean) => {
    setOfflineState(v);
    if (!v && queue.length) {
      const res = await replay(queue);
      setQueue([]);
      saveQueue([]);
      const ok = res.filter((r) => r.status === "ok").length;
      const dup = res.filter((r) => r.status === "duplicate").length;
      const bad = res.filter((r) => !["ok", "duplicate"].includes(r.status));
      toast(`Back online — synced ${ok}, duplicates ignored ${dup}` +
        (bad.length ? `, ${bad.length} conflict(s): ${bad.map((b) => b.detail).join("; ")}` : ""), bad.length > 0);
      refresh();
    }
  };

  const submitOp = async (kind: string, op: Record<string, unknown>, label: string) => {
    const full = { ...op, idempotency_key: newKey(), occurred_at: new Date().toISOString().slice(0, 19) };
    if (offline) {
      enqueue({ kind, op: full, label });
      toast(`Saved on this device (offline): ${label}`);
      return true;
    }
    try {
      const r = await api<{ status: string; variance?: number }>(`/api/inventory/${kind}`, { body: full });
      toast(r.variance !== undefined ? `Count recorded · variance ${r.variance >= 0 ? "+" : ""}${r.variance}` : `Recorded: ${label}`);
      refresh();
      return true;
    } catch (e: any) {
      toast(e.message, true);
      return false;
    }
  };

  const fname = useCallback((id: string | null | undefined) =>
    meta?.facilities.find((f) => f.id === id)?.name || id || "", [meta]);

  const value = useMemo(() => ({
    who, setWho, offline, setOffline, queue, enqueue, toast, tick, refresh, meta, match, openMatch, page, go, submitOp, fname,
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }), [who, offline, queue, tick, meta, match, page, fname]);

  return (
    <C.Provider value={value}>
      {children}
      {msg && <div className={"toast" + (msg.err ? " err" : "")} role="status">{msg.text}</div>}
    </C.Provider>
  );
}
