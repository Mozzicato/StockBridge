# StockBridge

**The bridge between a hospital that is running out of a medicine and the one down the road that is about to throw it away.**

StockBridge is a low-friction stock ledger and a safe redistribution network for public, private and primary-care facilities. It records how stock moves, predicts shortages and expiries, and coordinates verified, auditable transfers between facilities. Staff can feed it from WhatsApp messages and photos of the paper bin cards they already keep.

*10Alytics Global Hackathon 2026 · Health track · SDG 12 (Responsible Consumption and Production)*

**Live demo:** https://stockbridge-production-78725adc.up.railway.app · **Pitch deck:** [PDF](docs/StockBridge_pitch_deck.pdf) · **Demo video:** [MP4](docs/StockBridge_demo.mp4) · **Analysis:** [notebook](notebooks/stockbridge_analysis.ipynb)

![Network command](docs/screenshots/01-network.png)

---

## The problem

Essential-medicine shortages and medicine waste happen **at the same time in the same city**. One hospital's labour ward runs out of oxytocin. Three kilometres away, a private clinic writes off a batch that expired on its shelf. Each facility plans alone:

- **Waste (SDG 12.4, 12.5).** Expired medicines become pharmaceutical waste that needs hazardous disposal.
- **Unnecessary procurement (SDG 12.2).** Stockouts trigger emergency purchases at premium prices, while usable stock sits idle nearby.
- **Patients go without.** Today, pharmacists ask "who has X?" in WhatsApp groups. Those answers are unverified, nothing gets reserved, and nothing is auditable.

Existing logistics systems mostly move stock **down** a supply chain (government or distributor → facility). StockBridge moves it **sideways**, between facilities. In operations research this is called *lateral transshipment*.

## What StockBridge does

| | Capability | Why it matters |
|---|---|---|
| ✉ | **WhatsApp & photo capture** (Claude Haiku 5.5) | Staff text updates in Nigerian English or Pidgin, or photograph a bin card. AI produces *draft* entries with uncertain fields flagged and balance errors detected. A person confirms before anything changes. |
| ≡ | **Double-entry stock ledger** | Quantities are never edited. Every event moves units between buckets (`on_hand → reserved → in_transit → on_hand`) and sums to zero, so stock is conserved across the whole network and fully auditable. |
| ◎ | **Shortage & expiry intelligence** | Days of stock against the next confirmed resupply. First-expiry-first-out projection of what will expire unused. Unmet requests added back so stockouts don't hide demand. |
| ✓ | **Data-confidence score** | Trust in each stock figure halves every 7 days since the last physical count. Stale figures can't be matched until someone re-counts. |
| ⇄ | **Eligibility-first matching** | Donor reserve, use-before-expiry, cold chain at both ends and in transit, data freshness and travel time are hard checks. Only then are donors ranked. Every rejection shows its reason. |
| ↻ | **Expiry rescue** | The donor's incentive: stock that would expire unused gets used instead of written off, and that value is recovered. |
| ⛟ | **Safe transfer lifecycle** | `REQUESTED → APPROVED → RESERVED → DISPATCHED → RECEIVED → COMPLETED` (or `DISPUTED`). Stock is reserved so it can't be promised twice, and stays in transit until the recipient confirms. |
| ⚡ | **Offline-first** | Actions queue on the device with idempotency keys and replay exactly once. Conflicts, such as two phones issuing the last units, are detected, not silently applied. |
| 🔒 | **Privacy & access control** | Other facilities see only status and availability bands, never exact stock. Role- and facility-scoped permissions, with an audit log of who did what. |
| ↑ | **Escalation, not fake matches** | When the network genuinely can't cover a need, StockBridge recommends one consolidated order to the State Central Medical Store. |

## Impact (simulated)

We replayed the same 12-facility network for 90 days with identical demand, supply delays, partial fills and short-dated deliveries. The first run has each facility planning alone; the second runs StockBridge's matching. We repeated this across **10 independent random worlds** ([notebook](notebooks/stockbridge_analysis.ipynb)).

| Metric (90 days, 12 facilities) | Change with StockBridge (mean) | Range across 10 worlds |
|---|---|---|
| Stockout days | **−26%** | −19% to −35% |
| Patient demand left unmet | **−29%** | −18% to −39% |
| Value of medicines expired | **−88%** | −45% to −100% |
| Pharmaceutical waste (kg) | **−83%** | −31% to −100% |
| Emergency purchases avoided | **56 per quarter** | 43 to 70 |
| Emergency procurement spend saved | **₦7.6M per quarter** | ₦5.4M to ₦9.0M |
| Transport + waste CO₂e | **+33%** ⚠ | +16% to +52% |

**A trade-off we report rather than hide.** Medicines are light, so the waste avoided carries little carbon, while courier runs add kilometres. Consolidating transfers into scheduled "bridge runs" already cut trips by more than half. Routing via existing distributor vehicles is next. The embedded emissions of replacement manufacturing are not counted, which favours the baseline.

> All facilities are fictional and all data is simulated. Unit costs (₦) and emission factors are illustrative assumptions in [`backend/app/engines/config.py`](backend/app/engines/config.py).

## Demo story (3 minutes)

1. **Network → Recommended actions.** Surulere Maternity has 2.5 days of oxytocin left, and resupply is 7 days away.
2. **Review match.** Yaba Mainland is the best match: 24 minutes away, cold chain on both ends, and a batch that would otherwise **expire unused**. Six other facilities are rejected, each with its reason: no cold storage, needs its own stock, counted 20 days ago, or too far for a cold-chain run.
3. **Request → Yaba pharmacist verifies and approves → stock reserved → cold box confirmed → dispatched.**
4. **Go offline**, confirm receipt on the device, then reconnect. It syncs exactly once, and both ledgers reconcile.
5. **Capture.** Send *"Gave labour ward 20 oxy amp this morning. Maternity ask for mag sulphate 10 but we no get."* Or tap the **sample bin card photo**: the AI extracts 6 entries and flags the card's 20-unit balance error.
6. **Magnesium sulphate.** No facility can safely spare it, so StockBridge escalates one consolidated order instead of five emergency buys.
7. **Impact** and **Ledger** pages: the 90-day replay, and proof that all 13,000+ events balance to zero.

Use the **Acting as** menu to switch between storekeeper, pharmacist, logistics rider and network coordinator. Permissions change accordingly.

| Match & reasons | Transfer lifecycle | WhatsApp capture | Impact |
|---|---|---|---|
| ![](docs/screenshots/03-match-rejected.png) | ![](docs/screenshots/06-transfer-completed.png) | ![](docs/screenshots/08-capture-whatsapp.png) | ![](docs/screenshots/09-impact.png) |

## Architecture

```
WhatsApp text / bin-card photo ──► Claude Haiku 5.5 (OpenRouter) ──► draft entries ──► human confirms ─┐
Store actions (web / phone, offline queue + idempotency keys) ──────────────────────────────────────┤
                                                                                                    ▼
                                    Double-entry ledger  (events + postings, append-only, sums to zero)
                                                                                                    │
            ┌──────────────────────────── derived on demand, never stored ─────────────────────────┤
            ▼                         ▼                          ▼                                  ▼
   demand (recency-weighted     shortage risk (days of     surplus & FEFO expiry       data confidence
   issues + unmet requests)     stock vs. resupply)        risk (donor reserve)        (count-age decay)
            └─────────────────────────────► matching engine: hard checks → transparent score
                                                        │
                       transfer lifecycle (reserve → dispatch → receive) ──► posts back to the ledger
```

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2. SQLite by default, Postgres via `DATABASE_URL`. A modular monolith: `ledger.py`, `engines/analytics.py`, `engines/matching.py`, `engines/simulate.py`, `transfers.py`, `capture.py`.
- **Frontend:** React 18 + TypeScript (Vite), Leaflet map, Recharts. Served by FastAPI as one deployable.
- **AI:** Claude Haiku 5.5 via OpenRouter, with structured JSON output validated by Pydantic. Without a key, text capture falls back to a deterministic rule parser.

### Ledger buckets
`supplier` (external source) · `on_hand` · `reserved` · `in_transit` · `consumed` (issued to wards) · `expired` · `damaged` · `loss` (transit shortfall) · `variance` (count corrections). `GET /api/ledger/verify` proves that no event is unbalanced and that no physical balance is negative.

## Run it locally

```bash
# backend (Python 3.12)
cd backend
python -m venv .venv && .venv/Scripts/activate      # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example ../.env                           # add OPENROUTER_API_KEY for AI capture (optional)
uvicorn app.main:app --port 8000                     # seeds the simulated network on first start

# frontend (Node 20+), in another terminal
cd frontend && npm install && npm run dev            # http://localhost:5173 (proxies /api to :8000)
```

For a single server, run `npm run build` in `frontend/`. FastAPI then serves the app at http://localhost:8000.

**Reset demo data:** `curl -X POST localhost:8000/api/admin/reset` (send `X-Reset-Token` if `RESET_TOKEN` is set).

## Deploy

A single Docker image builds the frontend and serves everything:

```bash
docker build -t stockbridge .
docker run -p 8000:8000 -e OPENROUTER_API_KEY=... stockbridge
```

**Railway (how the live demo is deployed):**

```bash
railway init --name stockbridge
railway add --service stockbridge
railway variables --service stockbridge --set "OPENROUTER_API_KEY=..." --set "RESET_TOKEN=..."
railway up --service stockbridge     # builds the Dockerfile
railway domain --service stockbridge
```

**Render (alternative):** connect the repository. `render.yaml` defines the service. Set `OPENROUTER_API_KEY` in the dashboard. The SQLite database is ephemeral on the free tier and re-seeds itself on start. Set `DATABASE_URL` to a Postgres instance for persistence.

## Tests

```bash
cd backend && pytest -q        # 18 tests
```

These cover the scenarios that make the system trustworthy: receipt and issue balances, duplicate prevention, offline sync, two phones issuing the same last units (conflict), donor reserve, stale data, cold chain, expiry rescue ranking, escalation, expired batches never usable, rejected transfers keeping donor stock, in-transit stock unavailable at both ends, full reconciliation, short receipts disputed (and still balanced), reservations preventing double promises, AI drafts requiring confirmation, access control, and reversals.

`scripts/e2e_screens.py` drives the full demo in a real browser (Playwright) and regenerates the screenshots.

## Data & analysis

- `data/*.csv`: the simulated dataset (facilities, items, batches, 13,425 events, 26,850 postings, counts, purchase orders, unmet requests, today's network snapshot) and the simulation outputs. Regenerate with `cd backend && python ../scripts/export_data.py`.
- `notebooks/stockbridge_analysis.ipynb`: ledger conservation check, demand-forecast backtest (naive vs 28-day mean vs recency-weighted, by WAPE), network position, matching walkthrough, 90-day impact replay, robustness across 10 worlds, and sensitivity to the donor-reserve policy.

## API (selected)

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/network` | KPIs, facility statuses, alerts, expiry risk, recommended actions |
| GET | `/api/facilities/{id}/stock` | A facility's private stock position (own facility or coordinator only) |
| POST | `/api/inventory/{receive,issue,write-off,count,unmet}` | Ledger operations (idempotent) |
| POST | `/api/sync` | Replay an offline queue; per-item ok / duplicate / conflict |
| GET | `/api/match?recipient=&resource=` | Eligible donors (ranked) and rejected donors (with reasons), plan, escalation |
| POST | `/api/transfers`, `/api/transfers/{id}/{approve,reject,dispatch,receive,cancel}` | Transfer lifecycle |
| POST | `/api/capture/text`, `/api/capture/photo`, `/api/capture/{id}/confirm` | AI drafts, then human confirmation |
| GET | `/api/impact`, `/api/ledger/verify`, `/api/audit` | Impact, conservation proof, audit log |

Identity for the demo is passed in headers (`X-Actor`, `X-Role`, `X-Facility`), and every endpoint enforces role and facility scope. Production would put these behind signed tokens (OIDC/JWT); the authorisation checks stay the same.

## Safety, regulation and limits

- StockBridge **recommends**; licensed people **approve**. Medicine redistribution must follow NAFDAC and institutional procedures. No match makes a medicine legally or clinically transferable on its own.
- No patient data is stored. Alerts are operational warnings, not clinical decisions.
- The data is simulated. The first real-world step is validating workflows with hospital pharmacists and storekeepers: do stores keep bin cards per item, record issues per department, and who authorises transfers?

## Roadmap

1. Pilot with 3–5 facilities in one LGA. Calibrate demand and confidence parameters on real data.
2. Native WhatsApp Business API channel (today's capture flow is the same, minus the web UI).
3. Settlement for private ↔ public transfers (cost recovery or reciprocity credits).
4. State dashboard for Central Medical Stores: consolidated shortages feeding procurement.
5. Equipment lending (asset records, maintenance status, booking).
6. Routing with distributor vehicles to cut transfer emissions.

## Team

*Team name and members: add before submission.*
