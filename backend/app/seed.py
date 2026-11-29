"""Generate a deterministic, SIMULATED 90-day ledger history that ends in the designed scenarios.

Run:  python -m app.seed   (from backend/)
"""
import random
import uuid
from datetime import datetime, time, timedelta

import numpy as np
from sqlalchemy import insert

from .db import Base, SessionLocal, engine
from .ledger import today
from .models import (Batch, Event, ExpectedReceipt, Facility, Posting, Resource, StockCount, UnmetRequest)
from .reference_data import DEPARTMENTS, FACILITIES, PCN_LAPSED, PHC_ITEMS, RESOURCES, SCENARIOS

HISTORY_DAYS = 90


def carries(fac_kind: str, res_id: str) -> bool:
    return fac_kind != "phc" or res_id in PHC_ITEMS


def reset_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


def seed(seed_value: int = 7) -> dict:
    reset_db()
    rng = np.random.default_rng(seed_value)
    pyr = random.Random(seed_value)
    t = today()
    db = SessionLocal()

    for i, (fid, name, kind, area, lat, lon, cc, _) in enumerate(FACILITIES):
        valid = t - timedelta(days=30) if fid in PCN_LAPSED else t + timedelta(days=pyr.randint(120, 700))
        db.add(Facility(id=fid, name=name, kind=kind, area=area, lat=lat, lon=lon, cold_chain=cc, verified=True,
                        pcn_reg_no=f"PCN/LA/{'PHC' if kind == 'phc' else 'HP'}/{4100 + i}", pcn_valid_until=valid))
    for rid, name, cat, unit, cost, cc, wkg, crit, lead, _, kw, ctrl in RESOURCES:
        db.add(Resource(id=rid, name=name, category=cat, unit=unit, unit_cost_ngn=cost, cold_chain=cc,
                        waste_kg_per_unit=wkg, equivalence_group=rid, critical=crit, lead_time_days=lead, keywords=kw,
                        controlled=ctrl))
    db.commit()

    events, postings, counts, unmet, expected = [], [], [], [], []
    batch_seq = [0]

    def at(day_offset: int, hour: int | None = None) -> datetime:
        h = hour if hour is not None else pyr.randint(8, 17)
        return datetime.combine(t + timedelta(days=day_offset), time(h, pyr.randint(0, 59)))

    def new_batch(rid, expiry_offset):
        batch_seq[0] += 1
        b = Batch(resource_id=rid, batch_no=f"{rid}-{24000 + batch_seq[0]:05d}", expiry_date=t + timedelta(days=expiry_offset))
        db.add(b)
        db.flush()
        return b.id

    def event(etype, fid, rid, when, pairs, reference=None, source="import", actor="storekeeper"):
        eid = str(uuid.uuid4())
        events.append({"id": eid, "type": etype, "idempotency_key": f"seed:{eid}", "facility_id": fid,
                       "resource_id": rid, "actor": actor, "source": source, "reference": reference, "note": None,
                       "occurred_at": when, "recorded_at": when, "reverses_event_id": None})
        for bid, src, dst, q in pairs:
            postings.append({"event_id": eid, "facility_id": fid, "resource_id": rid, "batch_id": bid,
                             "bucket": src, "qty": -q, "occurred_at": when})
            postings.append({"event_id": eid, "facility_id": fid, "resource_id": rid, "batch_id": bid,
                             "bucket": dst, "qty": q, "occurred_at": when})

    for fid, _, kind, _, _, _, _, scale in FACILITIES:
        for rid, _, _, _, _, _, _, _, lead, base, _, _ in RESOURCES:
            if not carries(kind, rid):
                continue
            sc = SCENARIOS.get((fid, rid), {})
            lam = base * scale * sc.get("demand_mult", pyr.uniform(0.8, 1.2))
            daily = rng.poisson(lam, HISTORY_DAYS)  # index 0 = day -90 ... 89 = day -1

            # Two historical lots that are fully consumed by today
            h1_days, h2_days = range(0, 45), range(45, HISTORY_DAYS)
            waste1 = int(daily[list(h1_days)].sum() * pyr.uniform(0.0, 0.05))
            b1 = new_batch(rid, -35)
            b2 = new_batch(rid, pyr.randint(5, 25))
            q1 = int(daily[list(h1_days)].sum()) + waste1
            q2 = int(daily[list(h2_days)].sum())
            if q1:
                event("RECEIPT", fid, rid, at(-HISTORY_DAYS, 9), [(b1, "supplier", "on_hand", q1)], f"PO-{fid}-{rid}-1")
            if q2:
                event("RECEIPT", fid, rid, at(-45, 9), [(b2, "supplier", "on_hand", q2)], f"PO-{fid}-{rid}-2")
            for i, q in enumerate(daily):
                q = int(q)
                if q <= 0:
                    continue
                bid = b1 if i < 45 else b2
                parts = [q] if q < 4 or pyr.random() < 0.5 else [q // 2, q - q // 2]
                for part in parts:
                    event("ISSUE", fid, rid, at(-HISTORY_DAYS + i), [(bid, "on_hand", "consumed", part)],
                          pyr.choice(DEPARTMENTS))
            if waste1:
                event("WRITE_OFF", fid, rid, at(-34, 16), [(b1, "on_hand", "expired", waste1)], "expired")

            # Today's on-hand lots
            lots = list(sc.get("lots", []))
            # malaria RDTs are short network-wide (scenario 7); everything else is randomly stocked
            # (others hold 22-30 days: "watch", and below the 37-day donor reserve, so nobody can share)
            dos = sc.get("dos", pyr.uniform(22, 30) if rid == "RDT" else pyr.uniform(18, 55))
            if dos > 0:
                lots.append((max(1, int(round(dos * lam))), pyr.randint(150, 540)))
            final_qty = 0
            for j, (q, exp_days) in enumerate(lots):
                bid = new_batch(rid, exp_days)
                event("RECEIPT", fid, rid, at(-pyr.randint(8, 20), 10), [(bid, "supplier", "on_hand", q)],
                      f"PO-{fid}-{rid}-{3 + j}")
                final_qty += q

            age = sc.get("count_age", pyr.randint(0, 5))
            counts.append({"facility_id": fid, "resource_id": rid, "counted_qty": final_qty, "system_qty": final_qty,
                           "actor": "storekeeper", "counted_at": at(-age, 16)})
            if "eta" in sc:
                expected.append({"facility_id": fid, "resource_id": rid, "qty": int(lam * 30),
                                 "eta": t + timedelta(days=sc["eta"]), "reference": f"PO-{fid}-{rid}-NEXT"})
            elif pyr.random() < 0.4:
                expected.append({"facility_id": fid, "resource_id": rid, "qty": int(lam * 30),
                                 "eta": t + timedelta(days=pyr.randint(3, lead)), "reference": f"PO-{fid}-{rid}-NEXT"})
            if sc.get("unmet"):
                for d in range(1, 11):
                    unmet.append({"facility_id": fid, "resource_id": rid, "qty": max(1, int(lam * 0.6)),
                                  "department": "Maternity", "at": at(-d)})

    db.commit()
    with engine.begin() as conn:
        conn.execute(insert(Event), events)
        for i in range(0, len(postings), 5000):
            conn.execute(insert(Posting), postings[i:i + 5000])
        conn.execute(insert(StockCount), counts)
        if unmet:
            conn.execute(insert(UnmetRequest), unmet)
        conn.execute(insert(ExpectedReceipt), expected)
    db.close()
    return {"events": len(events), "postings": len(postings), "facilities": len(FACILITIES),
            "resources": len(RESOURCES)}


if __name__ == "__main__":
    print(seed())
