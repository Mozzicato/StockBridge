export type Identity = { key: string; label: string; name: string; role: string; facility: string | null };

export const PRESETS: Identity[] = [
  { key: "coord", label: "Network coordinator (State)", name: "Coordinator Adeyemi", role: "coordinator", facility: null },
  { key: "sur-sk", label: "Surulere Maternity · Storekeeper", name: "Storekeeper Bisi", role: "storekeeper", facility: "SUR" },
  { key: "yab-ph", label: "Yaba Mainland · Pharmacist", name: "Pharm. Okafor", role: "pharmacist", facility: "YAB" },
  { key: "yab-sk", label: "Yaba Mainland · Storekeeper", name: "Storekeeper Tunde", role: "storekeeper", facility: "YAB" },
  { key: "osh-sk", label: "Oshodi Community · Storekeeper", name: "Storekeeper Ngozi", role: "storekeeper", facility: "OSH" },
  { key: "mus-sk", label: "Mushin PHC · Storekeeper", name: "Storekeeper Halima", role: "storekeeper", facility: "MUS" },
  { key: "lek-ph", label: "Lekki Specialist · Pharmacist", name: "Pharm. Daniels", role: "pharmacist", facility: "LEK" },
  { key: "age-ph", label: "Agege General · Pharmacist", name: "Pharm. Bello", role: "pharmacist", facility: "AGE" },
  { key: "vic-ph", label: "Victoria Island · Pharmacist", name: "Pharm. Cole", role: "pharmacist", facility: "VIC" },
  { key: "log", label: "Logistics rider (network)", name: "Rider Musa", role: "logistics", facility: null },
];

let identity: Identity = PRESETS[0];
export const setIdentity = (i: Identity) => { identity = i; };
export const getIdentity = () => identity;

export class ApiError extends Error {
  status: number;
  constructor(status: number, msg: string) { super(msg); this.status = status; }
}

export async function api<T = any>(path: string, opts: { method?: string; body?: unknown; form?: FormData } = {}): Promise<T> {
  const headers: Record<string, string> = { "X-Role": identity.role, "X-Actor": identity.name };
  if (identity.facility) headers["X-Facility"] = identity.facility;
  let body: BodyInit | undefined;
  if (opts.form) body = opts.form;
  else if (opts.body !== undefined) { headers["Content-Type"] = "application/json"; body = JSON.stringify(opts.body); }
  const r = await fetch(path, { method: opts.method || (body ? "POST" : "GET"), headers, body });
  if (!r.ok) {
    let msg = r.statusText;
    try { const j = await r.json(); msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail); } catch { /* keep */ }
    throw new ApiError(r.status, msg);
  }
  return r.json();
}

/* ---------- offline queue: operations recorded without connectivity, replayed idempotently ---------- */
export type QueuedOp = { kind: string; op: Record<string, unknown>; label: string; identity: Identity };
const QKEY = "stockbridge.queue";

export function loadQueue(): QueuedOp[] {
  try { return JSON.parse(localStorage.getItem(QKEY) || "[]"); } catch { return []; }
}
export function saveQueue(q: QueuedOp[]) {
  try { localStorage.setItem(QKEY, JSON.stringify(q)); } catch { /* storage unavailable: queue lives in memory */ }
}
export const newKey = () => (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random()}`);

export async function replay(queue: QueuedOp[]) {
  const results: { label: string; status: string; detail?: string }[] = [];
  const prev = identity;
  for (const q of queue) {
    identity = q.identity;
    try {
      const r = await api<{ results: { status: string; detail?: string }[] }>("/api/sync", { body: [{ kind: q.kind, op: q.op }] });
      results.push({ label: q.label, ...r.results[0] });
    } catch (e: any) {
      results.push({ label: q.label, status: "error", detail: e.message });
    }
  }
  identity = prev;
  return results;
}

export const ngn = (v: number) => "₦" + Math.round(v).toLocaleString("en-NG");
export const fmt = (v: number, d = 0) => Number(v).toLocaleString("en-NG", { maximumFractionDigits: d, minimumFractionDigits: d });
export const STATUS_LABEL: Record<string, string> = { critical: "Critical", at_risk: "At risk", watch: "Watch", normal: "OK" };
export const STATUS_COLOR: Record<string, string> = { critical: "#c0362c", at_risk: "#d0731d", watch: "#b8960f", normal: "#2f8a4c" };
