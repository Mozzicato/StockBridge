"""The inventory ledger: the only code allowed to change stock.

Guarantees
  * every event's postings sum to zero, per batch (stock is conserved)
  * the same idempotency key is never applied twice (safe offline re-sync)
  * on_hand / reserved / in_transit can never go negative (two people cannot
    issue — or promise — the same last units; the second gets a 409 conflict)
  * history is append-only: corrections are reversal events, never edits
"""
import threading
import uuid
from collections import defaultdict
from datetime import date, datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import Batch, Event, Posting, StockCount

PHYSICAL = ("on_hand", "reserved", "in_transit")
_lock = threading.Lock()  # serialises balance checks; Postgres deploys would use SELECT ... FOR UPDATE


class LedgerError(Exception):
    status_code = 400


class ConflictError(LedgerError):
    status_code = 409


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def today() -> date:
    return utcnow().date()


# ---------------------------------------------------------------- balances

def balance(db: Session, facility_id: str | None, batch_id: int, bucket: str) -> int:
    q = select(func.coalesce(func.sum(Posting.qty), 0)).where(
        Posting.batch_id == batch_id, Posting.bucket == bucket)
    q = q.where(Posting.facility_id.is_(None)) if facility_id is None else q.where(Posting.facility_id == facility_id)
    return int(db.scalar(q) or 0)


def batch_balances(db: Session, facility_id: str, resource_id: str, bucket: str = "on_hand",
                   include_expired: bool = False) -> list[tuple[Batch, int]]:
    """Batches with a positive balance, earliest expiry first (FEFO)."""
    rows = db.execute(
        select(Batch, func.sum(Posting.qty))
        .join(Posting, Posting.batch_id == Batch.id)
        .where(Posting.facility_id == facility_id, Posting.resource_id == resource_id, Posting.bucket == bucket)
        .group_by(Batch.id)
        .having(func.sum(Posting.qty) > 0)
        .order_by(Batch.expiry_date, Batch.id)
    ).all()
    t = today()
    return [(b, int(q)) for b, q in rows if include_expired or b.expiry_date >= t]


def usable_qty(db: Session, facility_id: str, resource_id: str) -> int:
    return sum(q for _, q in batch_balances(db, facility_id, resource_id))


# ---------------------------------------------------------------- core post

def post_event(db: Session, *, type: str, idempotency_key: str | None, postings: list[dict],
               facility_id: str | None, resource_id: str | None, actor: str = "system",
               source: str = "manual", occurred_at: datetime | None = None, reference: str | None = None,
               note: str | None = None, reverses: str | None = None, commit: bool = True) -> tuple[Event, bool]:
    """Validate and append an event. Returns (event, created). created=False means duplicate."""
    key = idempotency_key or str(uuid.uuid4())
    with _lock:
        existing = db.scalar(select(Event).where(Event.idempotency_key == key))
        if existing:
            return existing, False

        per_batch = defaultdict(int)
        for p in postings:
            if p["bucket"] not in ("on_hand", "reserved", "in_transit", "supplier", "consumed",
                                   "expired", "damaged", "loss", "variance"):
                raise LedgerError(f"unknown bucket {p['bucket']}")
            per_batch[p["batch_id"]] += p["qty"]
        if not postings or any(v != 0 for v in per_batch.values()):
            raise LedgerError("unbalanced event: postings must sum to zero per batch")

        # Non-negativity on physical buckets (net effect per facility/batch/bucket).
        deltas = defaultdict(int)
        for p in postings:
            if p["bucket"] in PHYSICAL:
                deltas[(p.get("facility_id"), p["batch_id"], p["bucket"])] += p["qty"]
        for (fac, bid, bucket), d in deltas.items():
            if d < 0:
                current = balance(db, fac, bid, bucket)
                if current + d < 0:
                    raise ConflictError(
                        f"insufficient {bucket} for batch {bid} at {fac}: have {current}, need {-d}")

        occurred = occurred_at or utcnow()
        ev = Event(id=str(uuid.uuid4()), type=type, idempotency_key=key, facility_id=facility_id,
                   resource_id=resource_id, actor=actor, source=source, reference=reference, note=note,
                   occurred_at=occurred, recorded_at=utcnow(), reverses_event_id=reverses)
        db.add(ev)
        for p in postings:
            db.add(Posting(event_id=ev.id, facility_id=p.get("facility_id"), resource_id=p["resource_id"],
                           batch_id=p["batch_id"], bucket=p["bucket"], qty=p["qty"], occurred_at=occurred))
        if commit:
            db.commit()
        else:
            db.flush()
        return ev, True


def _pair(fac, res, batch_id, src_bucket, dst_bucket, qty, src_fac=None, dst_fac=None):
    return [
        {"facility_id": src_fac if src_fac is not None else fac, "resource_id": res, "batch_id": batch_id,
         "bucket": src_bucket, "qty": -qty},
        {"facility_id": dst_fac if dst_fac is not None else fac, "resource_id": res, "batch_id": batch_id,
         "bucket": dst_bucket, "qty": qty},
    ]


def _fefo_allocate(db, facility_id, resource_id, qty, bucket="on_hand", min_expiry: date | None = None):
    alloc, remaining = [], qty
    for b, have in batch_balances(db, facility_id, resource_id, bucket):
        if min_expiry and b.expiry_date < min_expiry:
            continue
        take = min(have, remaining)
        if take > 0:
            alloc.append((b, take))
            remaining -= take
        if remaining == 0:
            break
    if remaining > 0:
        available = qty - remaining
        raise ConflictError(f"only {available} usable units available, {qty} requested")
    return alloc


# ---------------------------------------------------------------- operations

def get_or_create_batch(db: Session, resource_id: str, batch_no: str, expiry: date) -> Batch:
    b = db.scalar(select(Batch).where(Batch.resource_id == resource_id, Batch.batch_no == batch_no,
                                      Batch.expiry_date == expiry))
    if not b:
        b = Batch(resource_id=resource_id, batch_no=batch_no, expiry_date=expiry)
        db.add(b)
        db.flush()
    return b


def receive_stock(db, *, facility_id, resource_id, qty, batch_no, expiry_date, actor="storekeeper",
                  source="manual", idempotency_key=None, occurred_at=None, reference=None, note=None, commit=True):
    if qty <= 0:
        raise LedgerError("quantity must be positive")
    b = get_or_create_batch(db, resource_id, batch_no, expiry_date)
    return post_event(db, type="RECEIPT", idempotency_key=idempotency_key, facility_id=facility_id,
                      resource_id=resource_id, actor=actor, source=source, occurred_at=occurred_at,
                      reference=reference, note=note, commit=commit,
                      postings=_pair(facility_id, resource_id, b.id, "supplier", "on_hand", qty))


def issue_stock(db, *, facility_id, resource_id, qty, department="", actor="storekeeper", source="manual",
                idempotency_key=None, occurred_at=None, note=None, commit=True):
    if qty <= 0:
        raise LedgerError("quantity must be positive")
    postings = []
    for b, take in _fefo_allocate(db, facility_id, resource_id, qty):
        postings += _pair(facility_id, resource_id, b.id, "on_hand", "consumed", take)
    return post_event(db, type="ISSUE", idempotency_key=idempotency_key, facility_id=facility_id,
                      resource_id=resource_id, actor=actor, source=source, occurred_at=occurred_at,
                      reference=department or None, note=note, commit=commit, postings=postings)


def write_off(db, *, facility_id, resource_id, qty, reason="damaged", actor="storekeeper", source="manual",
              idempotency_key=None, occurred_at=None, note=None, batch_id=None, commit=True):
    if reason not in ("damaged", "expired"):
        raise LedgerError("reason must be damaged or expired")
    if batch_id:
        postings = _pair(facility_id, resource_id, batch_id, "on_hand", reason, qty)
    else:
        postings = []
        for b, take in _fefo_allocate(db, facility_id, resource_id, qty):
            postings += _pair(facility_id, resource_id, b.id, "on_hand", reason, take)
    return post_event(db, type="WRITE_OFF", idempotency_key=idempotency_key, facility_id=facility_id,
                      resource_id=resource_id, actor=actor, source=source, occurred_at=occurred_at,
                      reference=reason, note=note, commit=commit, postings=postings)


def record_count(db, *, facility_id, resource_id, counted_qty, actor="storekeeper", source="manual",
                 idempotency_key=None, occurred_at=None, commit=True):
    """A physical count is a verification. Variance becomes an ADJUSTMENT event."""
    occurred = occurred_at or utcnow()
    batches = batch_balances(db, facility_id, resource_id)
    system_qty = sum(q for _, q in batches)
    variance = counted_qty - system_qty
    ev = None
    if variance != 0:
        postings = []
        if variance < 0:  # missing stock: take from latest-expiry batches first
            remaining = -variance
            for b, have in reversed(batches):
                take = min(have, remaining)
                postings += _pair(facility_id, resource_id, b.id, "on_hand", "variance", take)
                remaining -= take
                if remaining == 0:
                    break
        else:
            if not batches:
                raise LedgerError("count found stock with no known batch — record a receipt instead")
            postings += _pair(facility_id, resource_id, batches[-1][0].id, "variance", "on_hand", variance)
        ev, _ = post_event(db, type="ADJUSTMENT", idempotency_key=idempotency_key, facility_id=facility_id,
                           resource_id=resource_id, actor=actor, source=source, occurred_at=occurred,
                           note=f"count variance {variance:+d}", commit=False, postings=postings)
    db.add(StockCount(facility_id=facility_id, resource_id=resource_id, counted_qty=counted_qty,
                      system_qty=system_qty, actor=actor, counted_at=occurred))
    if commit:
        db.commit()
    return {"system_qty": system_qty, "counted_qty": counted_qty, "variance": variance,
            "event_id": ev.id if ev else None}


def reverse_event(db, *, event_id, actor, reason, commit=True):
    ev = db.get(Event, event_id)
    if not ev:
        raise LedgerError("event not found")
    if db.scalar(select(Event).where(Event.reverses_event_id == event_id)):
        raise LedgerError("event already reversed")
    rows = db.scalars(select(Posting).where(Posting.event_id == event_id)).all()
    postings = [{"facility_id": p.facility_id, "resource_id": p.resource_id, "batch_id": p.batch_id,
                 "bucket": p.bucket, "qty": -p.qty} for p in rows]
    return post_event(db, type="REVERSAL", idempotency_key=f"reverse:{event_id}", facility_id=ev.facility_id,
                      resource_id=ev.resource_id, actor=actor, note=reason, reverses=event_id,
                      postings=postings, commit=commit)


# ---------------------------------------------------------------- transfers

def reserve_for_transfer(db, *, transfer_id, facility_id, resource_id, qty, min_expiry, actor, commit=False):
    alloc = _fefo_allocate(db, facility_id, resource_id, qty, min_expiry=min_expiry)
    postings = []
    for b, take in alloc:
        postings += _pair(facility_id, resource_id, b.id, "on_hand", "reserved", take)
    post_event(db, type="RESERVE", idempotency_key=f"{transfer_id}:reserve", facility_id=facility_id,
               resource_id=resource_id, actor=actor, reference=transfer_id, postings=postings, commit=commit)
    return [{"batch_id": b.id, "batch_no": b.batch_no, "expiry_date": b.expiry_date.isoformat(), "qty": take}
            for b, take in alloc]


def release_reservation(db, *, transfer_id, facility_id, resource_id, allocations, actor, commit=False):
    postings = []
    for a in allocations:
        postings += _pair(facility_id, resource_id, a["batch_id"], "reserved", "on_hand", a["qty"])
    post_event(db, type="RELEASE", idempotency_key=f"{transfer_id}:release", facility_id=facility_id,
               resource_id=resource_id, actor=actor, reference=transfer_id, postings=postings, commit=commit)


def dispatch_transfer(db, *, transfer_id, facility_id, resource_id, allocations, actor, commit=False):
    postings = []
    for a in allocations:
        postings += _pair(facility_id, resource_id, a["batch_id"], "reserved", "in_transit", a["qty"])
    post_event(db, type="DISPATCH", idempotency_key=f"{transfer_id}:dispatch", facility_id=facility_id,
               resource_id=resource_id, actor=actor, reference=transfer_id, postings=postings, commit=commit)


def receive_transfer(db, *, transfer_id, donor_id, recipient_id, resource_id, allocations, qty_received,
                     actor, source="manual", idempotency_key=None, occurred_at=None, commit=False):
    """in_transit (donor) -> on_hand (recipient); any shortfall -> loss. Batch identity is preserved."""
    remaining = qty_received
    postings = []
    for a in allocations:
        got = min(a["qty"], remaining)
        remaining -= got
        postings.append({"facility_id": donor_id, "resource_id": resource_id, "batch_id": a["batch_id"],
                         "bucket": "in_transit", "qty": -a["qty"]})
        if got:
            postings.append({"facility_id": recipient_id, "resource_id": resource_id, "batch_id": a["batch_id"],
                             "bucket": "on_hand", "qty": got})
        if a["qty"] - got:
            postings.append({"facility_id": recipient_id, "resource_id": resource_id, "batch_id": a["batch_id"],
                             "bucket": "loss", "qty": a["qty"] - got})
    return post_event(db, type="TRANSFER_RECEIPT", idempotency_key=idempotency_key or f"{transfer_id}:receive",
                      facility_id=recipient_id, resource_id=resource_id, actor=actor, source=source,
                      occurred_at=occurred_at, reference=transfer_id, postings=postings, commit=commit)


# ---------------------------------------------------------------- integrity

def verify_integrity(db: Session) -> dict:
    """Prove conservation: every event balances per batch, and no physical bucket is negative."""
    unbalanced = db.execute(
        select(Posting.event_id, Posting.batch_id, func.sum(Posting.qty))
        .group_by(Posting.event_id, Posting.batch_id).having(func.sum(Posting.qty) != 0)
    ).all()
    negatives = db.execute(
        select(Posting.facility_id, Posting.batch_id, Posting.bucket, func.sum(Posting.qty))
        .where(Posting.bucket.in_(PHYSICAL))
        .group_by(Posting.facility_id, Posting.batch_id, Posting.bucket).having(func.sum(Posting.qty) < 0)
    ).all()
    totals = dict(db.execute(select(Posting.bucket, func.sum(Posting.qty)).group_by(Posting.bucket)).all())
    n_events = db.scalar(select(func.count(Event.id)))
    n_postings = db.scalar(select(func.count(Posting.id)))
    return {
        "ok": not unbalanced and not negatives,
        "events": n_events, "postings": n_postings,
        "unbalanced_events": len(unbalanced), "negative_balances": len(negatives),
        "bucket_totals": {k: int(v) for k, v in totals.items()},
        "network_sum": int(sum(totals.values())),
    }
