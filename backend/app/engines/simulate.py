"""90-day network replay: the same demand and supply shocks, with and without StockBridge.

Both runs share identical random draws (common random numbers), so the difference
between them is caused by the policy alone:
  baseline     each facility manages alone; stockouts trigger emergency purchases;
               expiring stock is written off
  stockbridge  daily lateral transfers for facilities about to run out, plus proactive
               rescue of stock that would expire unused, under the same eligibility
               rules as the live matcher (cold chain, travel time, donor reserve)

Outputs are ESTIMATES from a simulated network, not observed outcomes.
"""
import math

import numpy as np

from ..reference_data import FACILITIES, PHC_ITEMS, RESOURCES
from . import config as C
from .matching import haversine_km

DAYS = 90
RUN_EVERY = 3  # scheduled consolidated "bridge run" every 3 days


def _loop_km(nodes: set) -> float:
    """Nearest-neighbour courier loop through the facilities involved (road km, round trip)."""
    nodes = list(nodes)
    if len(nodes) < 2:
        return 0.0
    route, left = [nodes[0]], set(nodes[1:])
    total = 0.0
    while left:
        cur = FACILITIES[route[-1]]
        nxt = min(left, key=lambda j: haversine_km(cur[4], cur[5], FACILITIES[j][4], FACILITIES[j][5]))
        total += haversine_km(cur[4], cur[5], FACILITIES[nxt][4], FACILITIES[nxt][5])
        route.append(nxt)
        left.remove(nxt)
    a, b = FACILITIES[route[-1]], FACILITIES[route[0]]
    total += haversine_km(a[4], a[5], b[4], b[5])
    return total * C.ROAD_FACTOR


def _travel_min(a, b):
    km = haversine_km(a[4], a[5], b[4], b[5]) * C.ROAD_FACTOR
    return km, km / C.URBAN_SPEED_KMH * 60 + C.HANDLING_MIN


def _draws(seed):
    rng = np.random.default_rng(seed)
    nF, nR = len(FACILITIES), len(RESOURCES)
    profile = {}
    for fi, f in enumerate(FACILITIES):
        for ri, r in enumerate(RESOURCES):
            if (f[2] == "phc" and r[0] not in PHC_ITEMS) or r[11]:  # controlled medicines are never transferred
                continue
            lam = r[9] * f[7] * rng.uniform(0.7, 1.3)
            # private facilities over-order, PHCs under-order — the imbalance that wastes stock
            bias = {"private": rng.uniform(1.4, 2.0), "public": rng.uniform(0.9, 1.1), "phc": rng.uniform(0.6, 0.9)}[f[2]]
            season = rng.uniform(0, 2 * math.pi)
            mult = 1 + 0.35 * np.sin(np.arange(DAYS) / 14 + season)
            if rng.random() < 0.35:  # mid-period demand shift (outbreak, referral change, ward closure)
                start = int(rng.integers(20, 60))
                mult[start:] *= rng.choice([0.45, 1.7])
            demand = rng.poisson(lam * mult)
            profile[(fi, ri)] = {
                "lam": lam, "bias": bias, "demand": demand, "review_offset": int(rng.integers(0, 14)),
                "delay": rng.choice([0, 0, 0, 7, 14, 21], size=20),          # supply delays per order
                "fill": rng.choice([1.0, 1.0, 1.0, 0.5], size=20),            # partial deliveries
                "shelf": rng.choice([365, 365, 240, 180, 90, 60], size=20),   # some deliveries arrive short-dated
                "start_shelf": int(rng.integers(20, 300)),
            }
    return profile, nF, nR


def run(policy: str, seed: int = 42) -> dict:
    profile, nF, nR = _draws(seed)
    REVIEW = 14
    lots = {k: [[int(p["lam"] * 25 * p["bias"]), p["start_shelf"]]] for k, p in profile.items()}  # [qty, expiry_day]
    pending = {k: [] for k in profile}  # [arrive_day, qty, shelf]
    orders = {k: 0 for k in profile}
    m = {"stockout_days": 0, "unmet_units": 0, "expired_units": 0, "expired_value": 0.0, "waste_kg": 0.0,
         "emergency_purchases": 0, "emergency_spend": 0.0, "transfers": 0, "transfer_km": 0.0,
         "rescued_units": 0, "rescued_value": 0.0, "trips": 0}
    hist = {k: [] for k in profile}
    cooldown = {}
    series = []
    travel = {}
    for a in range(nF):
        for b in range(nF):
            if a != b:
                travel[(a, b)] = _travel_min(FACILITIES[a], FACILITIES[b])

    def stock(k):
        return sum(q for q, _ in lots[k])

    def take(k, qty, day, min_expiry=None):
        got, moved = 0, []
        for lot in sorted(lots[k], key=lambda x: x[1]):
            if qty <= 0:
                break
            if min_expiry is not None and lot[1] < min_expiry:
                continue
            n = min(lot[0], qty)
            lot[0] -= n
            qty -= n
            got += n
            moved.append([n, lot[1]])
        lots[k] = [l for l in lots[k] if l[0] > 0]
        return got, moved

    for day in range(DAYS):
        # 1. arrivals
        for k in profile:
            arrived = [p for p in pending[k] if p[0] == day]
            for _, q, shelf in arrived:
                lots[k].append([q, day + shelf])
            pending[k] = [p for p in pending[k] if p[0] != day]
        # 2. expiry write-offs
        for k in profile:
            r = RESOURCES[k[1]]
            for lot in lots[k]:
                if lot[1] <= day and lot[0] > 0:
                    m["expired_units"] += lot[0]
                    m["expired_value"] += lot[0] * r[4]
                    m["waste_kg"] += lot[0] * r[6]
                    lot[0] = 0
            lots[k] = [l for l in lots[k] if l[0] > 0]
        # 3. demand (recorded so StockBridge can estimate demand from its own ledger)
        for k, p in profile.items():
            want = int(p["demand"][day])
            got, _ = take(k, want, day)
            hist[k].append(want)
            if got < want:
                m["unmet_units"] += want - got
                m["stockout_days"] += 1
        # 4. StockBridge lateral transfers (shortage + expiry rescue), consolidated into trips
        if policy == "stockbridge":
            trips, urgent_trips = set(), set()
            run_day = day % RUN_EVERY == 0

            def rate(k):  # trailing 14-day demand, the same signal the live engine uses
                h = hist[k][-14:]
                return max(sum(h) / len(h), 0.1) if h else profile[k]["lam"]

            def eligible(src, dst, ri):
                km, mins = travel[(src, dst)]
                if mins > C.MAX_TRAVEL_MIN:
                    return None
                if RESOURCES[ri][5] and (not FACILITIES[src][6] or not FACILITIES[dst][6]
                                         or mins > C.MAX_COLD_CHAIN_TRAVEL_MIN):
                    return None
                return km, mins

            for (fi, ri), p in profile.items():
                k = (fi, ri)
                lam_r = rate(k)
                urgent = stock(k) < lam_r * 1.5
                if stock(k) >= lam_r * 4 or cooldown.get(k, -99) > day - 5 or not (run_day or urgent):
                    continue
                need = int(lam_r * 14 - stock(k))
                if need < lam_r * 5:
                    continue
                donors = []
                for fj in range(nF):
                    kk = (fj, ri)
                    if fj == fi or kk not in profile:
                        continue
                    e = eligible(fj, fi, ri)
                    spare = stock(kk) - int(rate(kk) * (C.PROTECTION_DAYS + C.SAFETY_DAYS))
                    if e and spare > 0:
                        donors.append((e[1], fj, spare, e[0]))
                for mins, fj, spare, km in sorted(donors):
                    if need <= 0:
                        break
                    got, moved = take((fj, ri), min(need, spare), day, min_expiry=day + 10)
                    if got:
                        lots[k].extend([n, e] for n, e in moved)
                        need -= got
                        m["transfers"] += 1
                        (trips if run_day else urgent_trips).add((fj, fi, km))
                        cooldown[k] = day
            # proactive expiry rescue: stock that will expire unused moves to where it will be used
            for (fi, ri), p in (profile.items() if run_day else []):
                k = (fi, ri)
                r = RESOURCES[ri]
                lam_d = rate(k)
                used_before, at_risk_lots = 0.0, []
                for lot in sorted(lots[k], key=lambda x: x[1]):
                    absorb = max(0.0, lam_d * (lot[1] - day) - used_before)
                    used = min(lot[0], absorb)
                    used_before += used
                    risk = int(lot[0] - used)
                    if risk >= 5 and lot[1] - day <= 45:
                        at_risk_lots.append((lot[1], risk))
                for exp, risk in at_risk_lots:
                    best = None
                    for fj in range(nF):
                        kk = (fj, ri)
                        if fj == fi or kk not in profile:
                            continue
                        e = eligible(fi, fj, ri)
                        if not e:
                            continue
                        room = int(rate(kk) * (exp - day - 3) - stock(kk))
                        if room > 0 and (best is None or room > best[0]):
                            best = (room, fj, e[0])
                    if best:
                        got, moved = take(k, min(risk, best[0]), day, min_expiry=exp)
                        got_exact = sum(n for n, e in moved if e == exp)
                        lots[(best[1], ri)].extend([n, e] for n, e in moved)
                        if got:
                            m["transfers"] += 1
                            m["rescued_units"] += got_exact
                            m["rescued_value"] += got_exact * r[4]
                            trips.add((fi, best[1], best[2]))
            # scheduled bridge run: one courier loop through every facility involved today
            if trips:
                m["trips"] += 1
                m["transfer_km"] += _loop_km({f for a, b, _ in trips for f in (a, b)})
            # urgent same-day runs are separate round trips
            m["trips"] += len(urgent_trips)
            m["transfer_km"] += sum(2 * km for _, _, km in urgent_trips)
        # 5. replenishment: periodic review + emergency purchase on stockout
        for k, p in profile.items():
            r = RESOURCES[k[1]]
            if (day + p["review_offset"]) % REVIEW == 0:
                target = p["lam"] * (r[8] + REVIEW + C.SAFETY_DAYS) * p["bias"]
                on_order = sum(q for _, q, _ in pending[k])
                q = int(max(0, target - stock(k) - on_order))
                if q:
                    i = orders[k] % 20
                    orders[k] += 1
                    pending[k].append([day + r[8] + int(p["delay"][i]), int(q * p["fill"][i]), int(p["shelf"][i])])
            if stock(k) == 0 and not any(a - day <= 2 for a, _, _ in pending[k]):
                q = int(p["lam"] * 10)
                pending[k].append([day + 2, q, 200])
                m["emergency_purchases"] += 1
                m["emergency_spend"] += q * r[4] * 1.3  # emergency premium (assumption)
        series.append({"day": day + 1, "stockout_days": m["stockout_days"], "expired_value": round(m["expired_value"]),
                       "unmet_units": m["unmet_units"], "emergency_purchases": m["emergency_purchases"]})

    co2e = (m["waste_kg"] * C.CO2E_KG_PER_KG_PHARMA_WASTE
            + (m["emergency_purchases"] * C.EMERGENCY_PROCUREMENT_TRIP_KM + m["transfer_km"]) * C.CO2E_KG_PER_VEHICLE_KM)
    m["co2e_kg"] = round(co2e, 1)
    for key in ("expired_value", "waste_kg", "emergency_spend", "transfer_km", "rescued_value"):
        m[key] = round(m[key], 1)
    return {"policy": policy, "metrics": m, "series": series}


def compare(seed: int = 42) -> dict:
    base, sb = run("baseline", seed), run("stockbridge", seed)
    b, s = base["metrics"], sb["metrics"]

    def pct(k):
        return round(100 * (b[k] - s[k]) / b[k], 1) if b[k] else 0.0

    return {
        "seed": seed, "days": DAYS, "baseline": base, "stockbridge": sb,
        "improvement": {
            "stockout_days_avoided": b["stockout_days"] - s["stockout_days"], "stockout_days_pct": pct("stockout_days"),
            "unmet_units_avoided": b["unmet_units"] - s["unmet_units"], "unmet_pct": pct("unmet_units"),
            "expired_value_saved": round(b["expired_value"] - s["expired_value"]), "expired_value_pct": pct("expired_value"),
            "waste_kg_avoided": round(b["waste_kg"] - s["waste_kg"], 1), "waste_pct": pct("waste_kg"),
            "emergency_purchases_avoided": b["emergency_purchases"] - s["emergency_purchases"],
            "emergency_spend_saved": round(b["emergency_spend"] - s["emergency_spend"]),
            "co2e_kg_avoided": round(b["co2e_kg"] - s["co2e_kg"], 1), "co2e_pct": pct("co2e_kg"),
        },
    }


def compare_many(seeds=range(1, 11)) -> dict:
    """Robustness check: improvement across 10 independent random worlds."""
    results = [compare(s)["improvement"] for s in seeds]
    keys = results[0].keys()
    return {k: {"mean": round(float(np.mean([r[k] for r in results])), 1),
                "min": round(float(np.min([r[k] for r in results])), 1),
                "max": round(float(np.max([r[k] for r in results])), 1)} for k in keys}
