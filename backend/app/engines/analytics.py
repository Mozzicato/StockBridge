"""Resource intelligence: demand, days-of-stock, shortage risk, surplus, expiry risk, confidence.

Everything is derived from the ledger on demand — there is no stored "status" that can drift.
"""
import math
from collections import defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..ledger import PHYSICAL, today, utcnow
from ..models import Batch, ExpectedReceipt, Facility, Posting, Resource, StockCount, Transfer, UnmetRequest
from . import config as C


def _weights(n: int) -> list[float]:
    # newest day gets the highest weight
    return [0.5 ** ((n - 1 - i) / C.DEMAND_HALF_LIFE_DAYS) for i in range(n)]


def demand_rates(db: Session) -> dict[tuple[str, str], dict]:
    """Recency-weighted daily demand = issues (consumption proxy) + unmet requests (censored demand)."""
    n = C.DEMAND_WINDOW_DAYS
    start = today() - timedelta(days=n)
    series: dict[tuple, list[float]] = defaultdict(lambda: [0.0] * n)
    rows = db.execute(
        select(Posting.facility_id, Posting.resource_id, func.date(Posting.occurred_at), func.sum(Posting.qty))
        .where(Posting.bucket == "consumed", Posting.occurred_at >= start)
        .group_by(Posting.facility_id, Posting.resource_id, func.date(Posting.occurred_at))
    ).all()
    for fac, res, day, qty in rows:
        idx = (_as_date(day) - start).days
        if 0 <= idx < n:
            series[(fac, res)][idx] += qty
    unmet = db.execute(
        select(UnmetRequest.facility_id, UnmetRequest.resource_id, func.date(UnmetRequest.at), func.sum(UnmetRequest.qty))
        .where(UnmetRequest.at >= start)
        .group_by(UnmetRequest.facility_id, UnmetRequest.resource_id, func.date(UnmetRequest.at))
    ).all()
    unmet_tot = defaultdict(int)
    for fac, res, day, qty in unmet:
        idx = (_as_date(day) - start).days
        if 0 <= idx < n:
            series[(fac, res)][idx] += qty
            unmet_tot[(fac, res)] += qty
    w = _weights(n)
    out = {}
    for key, s in series.items():
        rate = sum(a * b for a, b in zip(s, w)) / sum(w)
        out[key] = {"rate": rate, "series": s, "unmet": unmet_tot.get(key, 0)}
    return out


def _as_date(v):
    """SQLite returns date() as text, Postgres as a date."""
    if isinstance(v, str):
        return date.fromisoformat(v[:10])
    if isinstance(v, datetime):
        return v.date()
    return v


def confidence_from_age(days: float) -> float:
    return round(0.5 ** (max(days, 0) / C.CONFIDENCE_HALF_LIFE_DAYS), 3)


def band(qty: int) -> str:
    if qty <= 0:
        return "none"
    if qty <= 50:
        return "1-50"
    if qty <= 200:
        return "51-200"
    return "200+"


def snapshot(db: Session) -> dict:
    """Full facility x resource position for the network. One pass, cached per request."""
    t = today()
    now = utcnow()
    facilities = {f.id: f for f in db.scalars(select(Facility)).all()}
    resources = {r.id: r for r in db.scalars(select(Resource)).all()}
    batches = {b.id: b for b in db.scalars(select(Batch)).all()}

    pos = db.execute(
        select(Posting.facility_id, Posting.resource_id, Posting.batch_id, Posting.bucket, func.sum(Posting.qty))
        .where(Posting.bucket.in_(PHYSICAL))
        .group_by(Posting.facility_id, Posting.resource_id, Posting.batch_id, Posting.bucket)
        .having(func.sum(Posting.qty) != 0)
    ).all()
    holdings = defaultdict(lambda: {"on_hand": [], "reserved": 0, "in_transit_out": 0, "expired_on_shelf": 0})
    for fac, res, bid, bucket, qty in pos:
        h = holdings[(fac, res)]
        b = batches[bid]
        if bucket == "on_hand":
            if b.expiry_date < t:
                h["expired_on_shelf"] += int(qty)
            else:
                h["on_hand"].append((b, int(qty)))
        elif bucket == "reserved":
            h["reserved"] += int(qty)
        else:
            h["in_transit_out"] += int(qty)

    last_count = dict(((f, r), c) for f, r, c in db.execute(
        select(StockCount.facility_id, StockCount.resource_id, func.max(StockCount.counted_at))
        .group_by(StockCount.facility_id, StockCount.resource_id)).all())

    expected = defaultdict(list)
    for er in db.scalars(select(ExpectedReceipt).where(ExpectedReceipt.eta >= t)).all():
        expected[(er.facility_id, er.resource_id)].append(er)

    inbound = defaultdict(int)
    for tr in db.scalars(select(Transfer).where(Transfer.status.in_(("RESERVED", "DISPATCHED")))).all():
        inbound[(tr.to_facility, tr.resource_id)] += tr.qty_reserved

    demand = demand_rates(db)
    keys = set(holdings) | set(demand) | set(expected)
    rows = []
    for fac_id, res_id in keys:
        if fac_id not in facilities or res_id not in resources:
            continue
        f, r = facilities[fac_id], resources[res_id]
        h = holdings[(fac_id, res_id)]
        d = demand.get((fac_id, res_id), {"rate": 0.0, "series": [], "unmet": 0})
        rate = d["rate"]
        lots = sorted(h["on_hand"], key=lambda x: x[0].expiry_date)
        usable = sum(q for _, q in lots)
        inb = inbound[(fac_id, res_id)]
        dos = (usable / rate) if rate > 0.05 else 999.0

        ers = sorted(expected[(fac_id, res_id)], key=lambda e: e.eta)
        replenish_days = (ers[0].eta - t).days if ers else r.lead_time_days
        expected_qty = ers[0].qty if ers else 0

        eff_dos = ((usable + inb) / rate) if rate > 0.05 else 999.0
        if rate <= 0.05:
            status = "normal"
        elif eff_dos < replenish_days:
            status = "critical" if eff_dos <= 3 or eff_dos < replenish_days / 2 else "at_risk"
        elif eff_dos < replenish_days + C.SAFETY_DAYS:
            status = "watch"
        else:
            status = "normal"
        shortfall = max(0, math.ceil(rate * (replenish_days + C.SAFETY_DAYS) - usable - inb)) if rate > 0.05 else 0

        # expiry risk: walk lots FEFO and see what demand can absorb before each expiry
        at_risk, used_before, lot_view, first_risk_expiry = 0, 0.0, [], None
        for b, q in lots:
            days_left = (b.expiry_date - t).days
            absorb = max(0.0, rate * days_left - used_before)
            used = min(q, absorb)
            risk = int(round(q - used))
            used_before += used
            at_risk += risk
            if risk > 0 and first_risk_expiry is None:
                first_risk_expiry = b.expiry_date
            lot_view.append({"batch_id": b.id, "batch_no": b.batch_no, "expiry_date": b.expiry_date.isoformat(),
                             "days_left": days_left, "qty": q, "at_risk": risk})

        surplus = max(0, int(usable - rate * (C.PROTECTION_DAYS + C.SAFETY_DAYS)))
        transferable = min(usable, max(surplus, at_risk))

        lc = last_count.get((fac_id, res_id))
        age = (now - lc).total_seconds() / 86400 if lc else 60.0
        conf = confidence_from_age(age)

        rows.append({
            "facility_id": fac_id, "facility": f.name, "resource_id": res_id, "resource": r.name,
            "unit": r.unit, "category": r.category, "cold_chain": r.cold_chain,
            "usable": usable, "reserved": h["reserved"], "in_transit_out": h["in_transit_out"],
            "inbound": inb, "expired_on_shelf": h["expired_on_shelf"],
            "daily_demand": round(rate, 2), "unmet_28d": d["unmet"],
            "days_of_stock": round(min(dos, 999), 1),
            "stockout_date": (t + timedelta(days=int(dos))).isoformat() if dos < 365 else None,
            "replenish_days": replenish_days, "expected_qty": expected_qty, "status": status,
            "shortfall": shortfall, "surplus": surplus, "expiry_at_risk": at_risk,
            "expiry_at_risk_value": round(at_risk * r.unit_cost_ngn),
            "first_risk_expiry": first_risk_expiry.isoformat() if first_risk_expiry else None,
            "transferable": transferable, "transferable_band": band(transferable),
            "confidence": conf, "last_counted": lc.isoformat() if lc else None,
            "days_since_count": round(age, 1), "lots": lot_view,
            "demand_series": [round(x, 1) for x in d["series"]],
        })
    return {"rows": rows, "facilities": facilities, "resources": resources}


def network_kpis(snap: dict) -> dict:
    rows = snap["rows"]
    return {
        "facilities": len(snap["facilities"]),
        "critical": sum(r["status"] == "critical" for r in rows),
        "at_risk": sum(r["status"] == "at_risk" for r in rows),
        "watch": sum(r["status"] == "watch" for r in rows),
        "expiry_units_at_risk": sum(r["expiry_at_risk"] for r in rows),
        "expiry_value_at_risk": sum(r["expiry_at_risk_value"] for r in rows),
        "stale_records": sum(r["confidence"] < C.CONFIDENCE_VERIFY for r in rows if r["usable"] > 0),
        "stock_value": round(sum(r["usable"] * snap["resources"][r["resource_id"]].unit_cost_ngn for r in rows)),
    }
