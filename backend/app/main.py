import functools
import os
from datetime import date, datetime, timedelta
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
load_dotenv(ROOT / "backend" / ".env")

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel  # noqa: E402
from sqlalchemy import func, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from . import capture, ledger, transfers  # noqa: E402
from .db import Base, engine, get_db  # noqa: E402
from .engines import config as C  # noqa: E402
from .engines.analytics import network_kpis, snapshot  # noqa: E402
from .engines.matching import find_matches, opportunities  # noqa: E402
from .engines.simulate import compare, compare_many  # noqa: E402
from .ledger import ConflictError, LedgerError, utcnow  # noqa: E402
from .models import (AuditLog, CaptureDraft, Event, Facility, Posting, Resource, Transfer,  # noqa: E402
                     UnmetRequest)

app = FastAPI(title="StockBridge API", version="1.0.0",
              description="Hospital stock ledger and safe redistribution network (simulated demo data).")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

ROLES = {"storekeeper", "pharmacist", "logistics", "coordinator"}


@app.on_event("startup")
def startup():
    Base.metadata.create_all(engine)
    from .db import SessionLocal
    with SessionLocal() as db:
        if not db.scalar(select(func.count(Facility.id))):
            from .seed import seed
            seed()


@app.exception_handler(LedgerError)
def ledger_error(_: Request, exc: LedgerError):
    return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})


# ---------------------------------------------------------------- identity & access

class Actor(BaseModel):
    name: str
    role: str
    facility_id: str | None


def actor(x_actor: str = Header("demo-user"), x_role: str = Header("coordinator"),
          x_facility: str | None = Header(None)) -> Actor:
    if x_role not in ROLES:
        raise HTTPException(401, f"unknown role {x_role}")
    return Actor(name=x_actor, role=x_role, facility_id=x_facility or None)


def require(a: Actor, roles: set[str], facility_id: str | None = None):
    if a.role not in roles:
        raise HTTPException(403, f"role '{a.role}' cannot do this (needs {', '.join(sorted(roles))})")
    if facility_id and a.role != "coordinator" and a.facility_id != facility_id:
        raise HTTPException(403, f"you act for {a.facility_id}, not {facility_id}")


def audit(db: Session, a: Actor, action: str, entity: str, detail: str = ""):
    db.add(AuditLog(at=utcnow(), actor=a.name, role=a.role, facility_id=a.facility_id, action=action,
                    entity=entity, detail=detail))
    db.commit()


# ---------------------------------------------------------------- reference

@app.get("/api/health")
def health():
    return {"ok": True, "ai": capture.ai_available(), "model": capture.MODEL}


@app.get("/api/meta")
def meta(db: Session = Depends(get_db)):
    fac = db.scalars(select(Facility)).all()
    res = db.scalars(select(Resource)).all()
    return {
        "facilities": [{"id": f.id, "name": f.name, "kind": f.kind, "area": f.area, "lat": f.lat, "lon": f.lon,
                        "cold_chain": f.cold_chain, "pcn_reg_no": f.pcn_reg_no,
                        "pcn_valid_until": f.pcn_valid_until.isoformat() if f.pcn_valid_until else None} for f in fac],
        "resources": [{"id": r.id, "name": r.name, "unit": r.unit, "category": r.category,
                       "cold_chain": r.cold_chain, "unit_cost_ngn": r.unit_cost_ngn, "critical": r.critical,
                       "controlled": r.controlled}
                      for r in res],
        "roles": sorted(ROLES), "ai": capture.ai_available(),
        "config": {"protection_days": C.PROTECTION_DAYS, "safety_days": C.SAFETY_DAYS,
                   "confidence_half_life_days": C.CONFIDENCE_HALF_LIFE_DAYS},
    }


# ---------------------------------------------------------------- network intelligence

def _strip_private(row: dict) -> dict:
    """What other facilities may see: status and availability band, not exact stock."""
    keep = ("facility_id", "facility", "resource_id", "resource", "unit", "status", "transferable_band",
            "confidence", "cold_chain")
    return {k: row[k] for k in keep}


@app.get("/api/network")
def network(db: Session = Depends(get_db), a: Actor = Depends(actor)):
    snap = snapshot(db)
    rows = snap["rows"]
    per_fac = {}
    for fid, f in snap["facilities"].items():
        fr = [r for r in rows if r["facility_id"] == fid]
        per_fac[fid] = {
            "id": fid, "name": f.name, "kind": f.kind, "area": f.area, "lat": f.lat, "lon": f.lon,
            "cold_chain": f.cold_chain,
            "critical": sum(r["status"] == "critical" for r in fr),
            "at_risk": sum(r["status"] == "at_risk" for r in fr),
            "watch": sum(r["status"] == "watch" for r in fr),
            "expiry_value_at_risk": sum(r["expiry_at_risk_value"] for r in fr),
            "shareable_items": sum(r["transferable"] > 0 for r in fr),
            "min_confidence": min((r["confidence"] for r in fr if r["usable"] > 0), default=1),
        }
    full = a.role == "coordinator"
    alerts = sorted([r for r in rows if r["status"] in ("critical", "at_risk")],
                    key=lambda r: (r["status"] != "critical", r["days_of_stock"]))
    expiring = sorted([r for r in rows if r["expiry_at_risk"] > 0], key=lambda r: -r["expiry_at_risk_value"])
    return {
        "kpis": network_kpis(snap), "facilities": list(per_fac.values()),
        "alerts": [r if full or r["facility_id"] == a.facility_id else _strip_private(r) for r in alerts],
        "expiring": [{k: r[k] for k in ("facility_id", "facility", "resource_id", "resource", "unit",
                                        "expiry_at_risk", "expiry_at_risk_value", "first_risk_expiry",
                                        "transferable_band")} for r in expiring],
        "opportunities": opportunities(snap),
    }


@app.get("/api/facilities/{facility_id}/stock")
def facility_stock(facility_id: str, db: Session = Depends(get_db), a: Actor = Depends(actor)):
    require(a, ROLES, facility_id)
    snap = snapshot(db)
    order = {"critical": 0, "at_risk": 1, "watch": 2, "normal": 3}
    rows = sorted([r for r in snap["rows"] if r["facility_id"] == facility_id],
                  key=lambda r: (order[r["status"]], r["days_of_stock"]))
    f = snap["facilities"][facility_id]
    return {"facility": {"id": f.id, "name": f.name, "kind": f.kind, "area": f.area, "cold_chain": f.cold_chain},
            "rows": rows}


@app.get("/api/events")
def events(facility_id: str | None = None, resource_id: str | None = None, limit: int = 40,
           db: Session = Depends(get_db), a: Actor = Depends(actor)):
    if facility_id:
        require(a, ROLES, facility_id)
    elif a.role != "coordinator":
        raise HTTPException(403, "only coordinators can read the network-wide ledger")
    q = select(Event).order_by(Event.recorded_at.desc(), Event.occurred_at.desc()).limit(min(limit, 200))
    if facility_id:
        q = q.where(Event.facility_id == facility_id)
    if resource_id:
        q = q.where(Event.resource_id == resource_id)
    evs = db.scalars(q).all()
    ids = [e.id for e in evs]
    posts = db.scalars(select(Posting).where(Posting.event_id.in_(ids))).all() if ids else []
    by = {}
    for p in posts:
        by.setdefault(p.event_id, []).append({"facility_id": p.facility_id, "batch_id": p.batch_id,
                                              "bucket": p.bucket, "qty": p.qty})
    return [{"id": e.id, "type": e.type, "facility_id": e.facility_id, "resource_id": e.resource_id,
             "actor": e.actor, "source": e.source, "reference": e.reference, "note": e.note,
             "occurred_at": e.occurred_at.isoformat(), "recorded_at": e.recorded_at.isoformat(),
             "reverses": e.reverses_event_id, "postings": by.get(e.id, [])} for e in evs]


# ---------------------------------------------------------------- inventory operations

class Op(BaseModel):
    facility_id: str
    resource_id: str
    qty: int
    batch_no: str | None = None
    expiry_date: date | None = None
    department: str | None = None
    reason: str | None = None
    idempotency_key: str | None = None
    occurred_at: datetime | None = None
    source: str = "manual"
    reference: str | None = None


def _apply_op(db: Session, a: Actor, kind: str, op: Op) -> dict:
    require(a, {"storekeeper", "pharmacist"}, op.facility_id)
    common = dict(facility_id=op.facility_id, resource_id=op.resource_id, actor=a.name, source=op.source,
                  idempotency_key=op.idempotency_key, occurred_at=op.occurred_at)
    if kind == "receive":
        if not op.batch_no or not op.expiry_date:
            raise LedgerError("batch number and expiry date are required to receive stock")
        ev, created = ledger.receive_stock(db, qty=op.qty, batch_no=op.batch_no, expiry_date=op.expiry_date,
                                           reference=op.reference, **common)
    elif kind == "issue":
        ev, created = ledger.issue_stock(db, qty=op.qty, department=op.department or "", **common)
    elif kind == "write-off":
        ev, created = ledger.write_off(db, qty=op.qty, reason=op.reason or "damaged", **common)
    elif kind == "count":
        out = ledger.record_count(db, counted_qty=op.qty, **{k: v for k, v in common.items() if k != "source"},
                                  source=op.source)
        audit(db, a, "count", f"{op.facility_id}/{op.resource_id}", str(out))
        return {"status": "ok", **out}
    elif kind == "unmet":
        db.add(UnmetRequest(facility_id=op.facility_id, resource_id=op.resource_id, qty=op.qty,
                            department=op.department or "", at=op.occurred_at or utcnow()))
        db.commit()
        return {"status": "ok"}
    else:
        raise HTTPException(404, "unknown operation")
    if created:
        audit(db, a, kind, f"{op.facility_id}/{op.resource_id}", f"{op.qty} event {ev.id}")
    return {"status": "ok" if created else "duplicate", "event_id": ev.id}


@app.post("/api/inventory/{kind}")
def inventory_op(kind: str, op: Op, db: Session = Depends(get_db), a: Actor = Depends(actor)):
    return _apply_op(db, a, kind, op)


class SyncItem(BaseModel):
    kind: str
    op: Op


@app.post("/api/sync")
def sync(items: list[SyncItem], db: Session = Depends(get_db), a: Actor = Depends(actor)):
    """Replay an offline queue. Each item is idempotent; conflicts are reported, not silently applied."""
    results = []
    for it in items:
        try:
            if it.kind == "transfer-receive":
                t = db.get(Transfer, it.op.reference)
                if not t:
                    raise LedgerError("unknown transfer")
                require(a, {"storekeeper", "pharmacist"}, t.to_facility)
                if t.status != "DISPATCHED" and any(h["status"] == "RECEIVED" for h in t.history):
                    results.append({"key": it.op.idempotency_key, "status": "duplicate"})
                    continue
                transfers.receive(db, t, actor=a.name, qty_received=it.op.qty, source="sync",
                                  idempotency_key=it.op.idempotency_key, occurred_at=it.op.occurred_at)
                results.append({"key": it.op.idempotency_key, "status": "ok"})
            else:
                it.op.source = "sync"
                r = _apply_op(db, a, it.kind, it.op)
                results.append({"key": it.op.idempotency_key, **r})
        except ConflictError as e:
            db.rollback()
            results.append({"key": it.op.idempotency_key, "status": "conflict", "detail": str(e)})
        except (LedgerError, HTTPException) as e:
            db.rollback()
            results.append({"key": it.op.idempotency_key, "status": "error",
                            "detail": getattr(e, "detail", str(e))})
    return {"results": results}


class Reverse(BaseModel):
    reason: str


@app.post("/api/events/{event_id}/reverse")
def reverse(event_id: str, body: Reverse, db: Session = Depends(get_db), a: Actor = Depends(actor)):
    ev = db.get(Event, event_id)
    if not ev:
        raise HTTPException(404, "event not found")
    require(a, {"pharmacist"}, ev.facility_id)
    rev, _ = ledger.reverse_event(db, event_id=event_id, actor=a.name, reason=body.reason)
    audit(db, a, "reverse", event_id, body.reason)
    return {"status": "ok", "event_id": rev.id}


# ---------------------------------------------------------------- matching & transfers

@app.get("/api/match")
def match(recipient: str, resource: str, qty: int | None = None, db: Session = Depends(get_db),
          a: Actor = Depends(actor)):
    return find_matches(snapshot(db), recipient, resource, qty)


def _tdict(db, t):
    fac = {f.id: f for f in db.scalars(select(Facility)).all()}
    res = {r.id: r for r in db.scalars(select(Resource)).all()}
    return transfers.to_dict(t, fac, res)


@app.get("/api/transfers")
def list_transfers(facility_id: str | None = None, db: Session = Depends(get_db), a: Actor = Depends(actor)):
    q = select(Transfer).order_by(Transfer.created_at.desc())
    if facility_id:
        q = q.where((Transfer.from_facility == facility_id) | (Transfer.to_facility == facility_id))
    return [_tdict(db, t) for t in db.scalars(q).all()]


class NewTransfer(BaseModel):
    recipient_id: str
    donor_id: str
    resource_id: str
    qty: int


@app.post("/api/transfers")
def new_transfer(body: NewTransfer, db: Session = Depends(get_db), a: Actor = Depends(actor)):
    require(a, {"storekeeper", "pharmacist"}, body.recipient_id)
    t = transfers.create(db, recipient_id=body.recipient_id, donor_id=body.donor_id, resource_id=body.resource_id,
                         qty=body.qty, actor=a.name)
    audit(db, a, "transfer.request", t.id, f"{body.qty} {body.resource_id} from {body.donor_id}")
    return _tdict(db, t)


class TransferAction(BaseModel):
    counted_qty: int | None = None
    qty_received: int | None = None
    condition: str = "good"
    cold_chain_confirmed: bool = False
    note: str = ""


@app.post("/api/transfers/{tid}/{action}")
def transfer_action(tid: str, action: str, body: TransferAction, db: Session = Depends(get_db),
                    a: Actor = Depends(actor)):
    t = db.get(Transfer, tid)
    if not t:
        raise HTTPException(404, "transfer not found")
    if action == "approve":
        require(a, {"pharmacist"}, t.from_facility)
        transfers.approve(db, t, actor=a.name, counted_qty=body.counted_qty)
    elif action == "reject":
        require(a, {"pharmacist"}, t.from_facility)
        transfers.reject(db, t, actor=a.name, note=body.note)
    elif action == "cancel":
        if a.facility_id not in (t.from_facility, t.to_facility) and a.role != "coordinator":
            raise HTTPException(403, "only the two facilities or a coordinator can cancel")
        transfers.cancel(db, t, actor=a.name, note=body.note)
    elif action == "dispatch":
        if a.role != "logistics":
            require(a, {"storekeeper", "pharmacist"}, t.from_facility)
        transfers.dispatch(db, t, actor=a.name, cold_chain_confirmed=body.cold_chain_confirmed)
    elif action == "receive":
        require(a, {"storekeeper", "pharmacist"}, t.to_facility)
        qty = body.qty_received if body.qty_received is not None else t.qty_reserved
        transfers.receive(db, t, actor=a.name, qty_received=qty, condition=body.condition)
    else:
        raise HTTPException(404, "unknown action")
    audit(db, a, f"transfer.{action}", tid, body.note)
    return _tdict(db, t)


# ---------------------------------------------------------------- capture (AI drafts)

def _catalog(db):
    return [{"id": r.id, "name": r.name, "unit": r.unit, "keywords": r.keywords}
            for r in db.scalars(select(Resource)).all()]


def _draft_dict(d: CaptureDraft):
    return {"id": d.id, "facility_id": d.facility_id, "channel": d.channel, "input_text": d.input_text,
            "extracted": d.extracted, "engine": d.engine, "status": d.status, "event_ids": d.event_ids,
            "created_at": d.created_at.isoformat()}


class TextCapture(BaseModel):
    facility_id: str
    text: str


@app.post("/api/capture/text")
def capture_text(body: TextCapture, db: Session = Depends(get_db), a: Actor = Depends(actor)):
    require(a, {"storekeeper", "pharmacist"}, body.facility_id)
    fac = db.get(Facility, body.facility_id)
    ext, eng = capture.extract_text(body.text, _catalog(db), fac.name)
    d = CaptureDraft(facility_id=body.facility_id, channel="whatsapp", input_text=body.text,
                     extracted=ext.model_dump(), engine=eng, created_at=utcnow())
    db.add(d)
    db.commit()
    return _draft_dict(d)


@app.post("/api/capture/photo")
async def capture_photo(facility_id: str = Form(...), caption: str = Form(""), file: UploadFile = File(...),
                        db: Session = Depends(get_db), a: Actor = Depends(actor)):
    require(a, {"storekeeper", "pharmacist"}, facility_id)
    data = await file.read()
    if len(data) > 8 * 1024 * 1024:
        raise HTTPException(413, "image too large (8 MB max)")
    fac = db.get(Facility, facility_id)
    try:
        ext, eng = capture.extract_image(data, file.content_type or "image/jpeg", caption, _catalog(db), fac.name)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(503, f"photo extraction unavailable: {e}") from e
    d = CaptureDraft(facility_id=facility_id, channel="photo", input_text=caption or file.filename or "photo",
                     extracted=ext.model_dump(), engine=eng, created_at=utcnow())
    db.add(d)
    db.commit()
    return _draft_dict(d)


class Confirm(BaseModel):
    transactions: list[capture.DraftTx]


@app.post("/api/capture/{draft_id}/confirm")
def capture_confirm(draft_id: int, body: Confirm, db: Session = Depends(get_db), a: Actor = Depends(actor)):
    d = db.get(CaptureDraft, draft_id)
    if not d or d.status != "pending":
        raise HTTPException(404, "pending draft not found")
    require(a, {"storekeeper", "pharmacist"}, d.facility_id)
    kinds = {"RECEIPT": "receive", "ISSUE": "issue", "DAMAGE": "write-off", "EXPIRED": "write-off",
             "COUNT": "count", "UNMET": "unmet"}
    results = []
    for i, tx in enumerate(body.transactions):
        if tx.resource_id == "UNKNOWN" or tx.quantity <= 0 and tx.type != "COUNT":
            results.append({"index": i, "status": "skipped", "detail": "unknown item or zero quantity"})
            continue
        when = None
        if tx.occurred_on:
            try:
                when = datetime.combine(date.fromisoformat(tx.occurred_on), datetime.min.time()) + timedelta(hours=12)
            except ValueError:
                when = None
        op = Op(facility_id=d.facility_id, resource_id=tx.resource_id, qty=tx.quantity, batch_no=tx.batch_no or None,
                expiry_date=date.fromisoformat(tx.expiry_date) if tx.expiry_date else None,
                department=tx.department, reason="expired" if tx.type == "EXPIRED" else "damaged",
                idempotency_key=f"draft:{d.id}:{i}", occurred_at=when,
                source="photo" if d.channel == "photo" else "whatsapp")
        try:
            results.append({"index": i, **_apply_op(db, a, kinds[tx.type], op)})
        except (LedgerError, HTTPException) as e:
            db.rollback()
            results.append({"index": i, "status": "error", "detail": getattr(e, "detail", str(e))})
    d.status = "confirmed" if any(r["status"] in ("ok", "duplicate") for r in results) else "pending"
    d.event_ids = [r.get("event_id") for r in results if r.get("event_id")]
    db.commit()
    return {"draft": _draft_dict(d), "results": results}


@app.get("/api/capture")
def capture_list(facility_id: str, db: Session = Depends(get_db), a: Actor = Depends(actor)):
    require(a, ROLES, facility_id)
    ds = db.scalars(select(CaptureDraft).where(CaptureDraft.facility_id == facility_id)
                    .order_by(CaptureDraft.created_at.desc()).limit(20)).all()
    return [_draft_dict(d) for d in ds]


# ---------------------------------------------------------------- impact & integrity

@functools.lru_cache(maxsize=4)
def _sim(seed: int):
    return compare(seed)


@functools.lru_cache(maxsize=1)
def _robust():
    return compare_many()


@app.get("/api/impact")
def impact(seed: int = 42, db: Session = Depends(get_db)):
    done = db.scalars(select(Transfer).where(Transfer.status.in_(("COMPLETED", "DISPUTED")))).all()
    keys = ("units_delivered", "rescued_units", "value_rescued_ngn", "procurement_avoided_ngn",
            "stockout_days_avoided", "waste_kg_avoided", "co2e_kg_net")
    live = {k: round(sum(t.impact.get(k, 0) for t in done), 2) for k in keys}
    live["transfers_completed"] = len(done)
    waste = dict(db.execute(select(Posting.bucket, func.sum(Posting.qty))
                            .where(Posting.bucket.in_(("expired", "damaged", "loss"))).group_by(Posting.bucket)).all())
    return {
        "live": live, "simulation": _sim(seed), "robustness": _robust(),
        "ledger_waste_units": {k: int(v) for k, v in waste.items()},
        "assumptions": {
            "co2e_kg_per_kg_pharma_waste": C.CO2E_KG_PER_KG_PHARMA_WASTE,
            "co2e_kg_per_vehicle_km": C.CO2E_KG_PER_VEHICLE_KM,
            "emergency_procurement_trip_km": C.EMERGENCY_PROCUREMENT_TRIP_KM,
            "note": "Emission factors and unit costs are illustrative assumptions; the network is simulated.",
        },
    }


@app.get("/api/ledger/verify")
def verify(db: Session = Depends(get_db)):
    return ledger.verify_integrity(db)


@app.get("/api/audit")
def audit_log(limit: int = 50, db: Session = Depends(get_db), a: Actor = Depends(actor)):
    q = select(AuditLog).order_by(AuditLog.at.desc()).limit(min(limit, 200))
    if a.role != "coordinator":
        q = q.where(AuditLog.facility_id == a.facility_id)
    return [{"at": x.at.isoformat(), "actor": x.actor, "role": x.role, "facility_id": x.facility_id,
             "action": x.action, "entity": x.entity, "detail": x.detail} for x in db.scalars(q).all()]


@app.post("/api/admin/reset")
def reset(x_reset_token: str | None = Header(None)):
    token = os.getenv("RESET_TOKEN")
    if token and x_reset_token != token:
        raise HTTPException(403, "bad reset token")
    from .seed import seed
    return seed()


# ---------------------------------------------------------------- frontend (single deployable)

DIST = ROOT / "frontend" / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        f = DIST / path
        return FileResponse(f if path and f.is_file() else DIST / "index.html")
