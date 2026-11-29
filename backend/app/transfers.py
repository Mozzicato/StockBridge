"""Transfer lifecycle. A transfer is never complete because someone clicked approve.

REQUESTED -> RESERVED (donor approved + stock reserved) -> DISPATCHED -> COMPLETED
                                                                     \\-> DISPUTED (received < sent)
REQUESTED -> REJECTED | CANCELLED ; RESERVED -> CANCELLED (reservation released)
"""
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import ledger
from .engines import config as C
from .engines.analytics import snapshot
from .engines.matching import find_matches, travel
from .ledger import LedgerError, today, utcnow
from .models import Facility, Resource, Transfer

ALLOWED = {
    "approve": {"REQUESTED"},
    "reject": {"REQUESTED"},
    "cancel": {"REQUESTED", "RESERVED"},
    "dispatch": {"RESERVED"},
    "receive": {"DISPATCHED"},
}


def _hist(t: Transfer, status: str, actor: str, note: str = ""):
    t.history = [*t.history, {"status": status, "at": utcnow().isoformat(), "actor": actor, "note": note}]
    t.status = status
    t.updated_at = utcnow()


def _guard(t: Transfer, action: str):
    if t.status not in ALLOWED[action]:
        raise LedgerError(f"cannot {action} a transfer that is {t.status}")


def create(db: Session, *, recipient_id, donor_id, resource_id, qty, actor) -> Transfer:
    if db.get(Resource, resource_id).controlled:
        raise LedgerError("controlled medicines cannot be transferred between facilities through StockBridge")
    snap = snapshot(db)
    m = find_matches(snap, recipient_id, resource_id, qty)
    cand = next((c for c in m["eligible"] if c["facility_id"] == donor_id), None)
    if not cand:
        rej = next((c for c in m["rejected"] if c["facility_id"] == donor_id), None)
        raise LedgerError(f"donor not eligible: {rej['reason'] if rej else 'no stock'}")
    n = db.scalar(select(Transfer.id).order_by(Transfer.created_at.desc()))
    seq = int(n.split("-")[1]) + 1 if n else 1001
    t = Transfer(id=f"TR-{seq}", resource_id=resource_id, from_facility=donor_id, to_facility=recipient_id,
                 qty_requested=min(qty, cand["offer"]), status="REQUESTED", reason=cand["reason_type"],
                 match_score=cand["score"], travel_min=cand["travel_min"], allocations=[], history=[],
                 impact={"km": cand["km"], "rescue_units_planned": cand["rescue_units"],
                         "needs_verification": cand["needs_verification"]},
                 created_at=utcnow(), updated_at=utcnow())
    _hist(t, "REQUESTED", actor, f"{t.qty_requested} requested (score {cand['score']})")
    db.add(t)
    db.commit()
    return t


def approve(db: Session, t: Transfer, *, actor, counted_qty: int | None = None) -> Transfer:
    _guard(t, "approve")
    if t.impact.get("needs_verification"):
        if counted_qty is None:
            raise LedgerError("donor stock figure is stale: record a physical count (counted_qty) to approve")
    if counted_qty is not None:
        ledger.record_count(db, facility_id=t.from_facility, resource_id=t.resource_id, counted_qty=counted_qty,
                            actor=actor, commit=False)
        db.flush()
    snap = snapshot(db)
    row = next((r for r in snap["rows"] if r["facility_id"] == t.from_facility and r["resource_id"] == t.resource_id), None)
    if not row or row["transferable"] <= 0:
        raise LedgerError("after verification the donor has nothing it can safely release")
    qty = min(t.qty_requested, row["transferable"])
    # The recipient must be able to use what it receives: prefer lots with enough shelf life left.
    min_expiry = today() + timedelta(days=7)
    t.allocations = ledger.reserve_for_transfer(db, transfer_id=t.id, facility_id=t.from_facility,
                                                resource_id=t.resource_id, qty=qty, min_expiry=min_expiry, actor=actor)
    t.qty_reserved = qty
    t.impact = {**t.impact, "rescue_units": min(qty, row["expiry_at_risk"]), "needs_verification": False}
    _hist(t, "APPROVED", actor, "Donor verified stock and approved release")
    _hist(t, "RESERVED", actor, f"{qty} reserved from {len(t.allocations)} batch(es), FEFO")
    db.commit()
    return t


def reject(db, t, *, actor, note=""):
    _guard(t, "reject")
    _hist(t, "REJECTED", actor, note or "Donor declined")
    db.commit()
    return t


def cancel(db, t, *, actor, note=""):
    _guard(t, "cancel")
    if t.status == "RESERVED":
        ledger.release_reservation(db, transfer_id=t.id, facility_id=t.from_facility, resource_id=t.resource_id,
                                   allocations=t.allocations, actor=actor)
    _hist(t, "CANCELLED", actor, note or "Cancelled; reservation released")
    db.commit()
    return t


def dispatch(db, t, *, actor, cold_chain_confirmed: bool = False):
    _guard(t, "dispatch")
    res = db.get(Resource, t.resource_id)
    if res.cold_chain and not cold_chain_confirmed:
        raise LedgerError("cold-chain item: confirm cold box / temperature log before dispatch")
    ledger.dispatch_transfer(db, transfer_id=t.id, facility_id=t.from_facility, resource_id=t.resource_id,
                             allocations=t.allocations, actor=actor)
    _hist(t, "DISPATCHED", actor, "In transit" + (" (cold chain confirmed)" if res.cold_chain else ""))
    db.commit()
    return t


def receive(db, t, *, actor, qty_received: int, condition: str = "good", source="manual",
            idempotency_key=None, occurred_at=None):
    _guard(t, "receive")
    if qty_received < 0 or qty_received > t.qty_reserved:
        raise LedgerError(f"received quantity must be between 0 and {t.qty_reserved}")
    snap = snapshot(db)
    rec = next((r for r in snap["rows"] if r["facility_id"] == t.to_facility and r["resource_id"] == t.resource_id), None)
    ledger.receive_transfer(db, transfer_id=t.id, donor_id=t.from_facility, recipient_id=t.to_facility,
                            resource_id=t.resource_id, allocations=t.allocations, qty_received=qty_received,
                            actor=actor, source=source, idempotency_key=idempotency_key, occurred_at=occurred_at)
    t.qty_received = qty_received
    _hist(t, "RECEIVED", actor, f"{qty_received}/{t.qty_reserved} received, condition {condition}")
    t.impact = {**t.impact, **compute_impact(db, t, rec)}
    _hist(t, "COMPLETED" if qty_received == t.qty_reserved else "DISPUTED", actor,
          "Both ledgers reconciled" if qty_received == t.qty_reserved else
          f"{t.qty_reserved - qty_received} unit(s) recorded as transit loss — investigate")
    db.commit()
    return t


def compute_impact(db, t: Transfer, rec_row: dict | None) -> dict:
    res = db.get(Resource, t.resource_id)
    got = t.qty_received
    rescued = min(got, t.impact.get("rescue_units", 0))
    rate = rec_row["daily_demand"] if rec_row else 0
    gap = max(0.0, (rec_row["replenish_days"] - rec_row["days_of_stock"])) if rec_row else 0
    stockout_days = round(min(got / rate, gap), 1) if rate > 0 else 0
    waste_kg = rescued * res.waste_kg_per_unit
    km = t.impact.get("km", 0)
    co2_avoided = (waste_kg * C.CO2E_KG_PER_KG_PHARMA_WASTE
                   + C.EMERGENCY_PROCUREMENT_TRIP_KM * C.CO2E_KG_PER_VEHICLE_KM
                   - 2 * km * C.CO2E_KG_PER_VEHICLE_KM)
    return {
        "units_delivered": got,
        "rescued_units": rescued,
        "value_rescued_ngn": round(rescued * res.unit_cost_ngn),
        "procurement_avoided_ngn": round(got * res.unit_cost_ngn),
        "stockout_days_avoided": stockout_days,
        "waste_kg_avoided": round(waste_kg, 2),
        "co2e_kg_net": round(co2_avoided, 2),
    }


def to_dict(t: Transfer, facilities: dict[str, Facility], resources: dict[str, Resource]) -> dict:
    f, to, r = facilities[t.from_facility], facilities[t.to_facility], resources[t.resource_id]
    return {
        "id": t.id, "status": t.status, "reason": t.reason, "resource_id": t.resource_id, "resource": r.name,
        "unit": r.unit, "cold_chain": r.cold_chain, "from_facility": t.from_facility, "from_name": f.name,
        "to_facility": t.to_facility, "to_name": to.name, "qty_requested": t.qty_requested,
        "qty_reserved": t.qty_reserved, "qty_received": t.qty_received, "match_score": t.match_score,
        "travel_min": t.travel_min, "allocations": t.allocations, "history": t.history, "impact": t.impact,
        "created_at": t.created_at.isoformat(), "updated_at": t.updated_at.isoformat(),
        "route": [[f.lat, f.lon], [to.lat, to.lon]],
    }
