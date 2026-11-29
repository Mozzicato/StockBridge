"""Redistribution matching: eligibility first, ranking second.

Hard constraints (any failure = not eligible, with the reason shown to the user):
  verified facility, stock exists, donor keeps its own reserve, recipient can use the
  stock before it expires, cold chain on both ends and within travel time, data fresh
  enough to trust, reachable by road.
Only then are eligible donors ranked by a transparent weighted score. A high score can
never override a failed safety check.
"""
import math
from datetime import date

from . import config as C


def haversine_km(a_lat, a_lon, b_lat, b_lon) -> float:
    r = 6371.0
    p1, p2 = math.radians(a_lat), math.radians(b_lat)
    dp, dl = p2 - p1, math.radians(b_lon - a_lon)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def travel(f_from, f_to) -> tuple[float, float]:
    km = haversine_km(f_from.lat, f_from.lon, f_to.lat, f_to.lon) * C.ROAD_FACTOR
    minutes = km / C.URBAN_SPEED_KMH * 60 + C.HANDLING_MIN
    return round(km, 1), round(minutes)


def _index(snap):
    return {(r["facility_id"], r["resource_id"]): r for r in snap["rows"]}


def find_matches(snap: dict, recipient_id: str, resource_id: str, qty: int | None = None) -> dict:
    facilities, resources = snap["facilities"], snap["resources"]
    idx = _index(snap)
    rec_fac, res = facilities[recipient_id], resources[resource_id]
    rec = idx.get((recipient_id, resource_id))
    rate_r = rec["daily_demand"] if rec else 0.0
    need = qty or (rec["shortfall"] if rec and rec["shortfall"] else max(1, math.ceil(rate_r * 14)))
    group = [rid for rid, r in resources.items() if r.equivalence_group == res.equivalence_group]
    if res.controlled:
        return {
            "recipient": {"facility_id": recipient_id, "facility": rec_fac.name, "lat": rec_fac.lat, "lon": rec_fac.lon,
                          "status": rec["status"] if rec else "unknown", "daily_demand": rate_r,
                          "days_of_stock": rec["days_of_stock"] if rec else None, "usable": rec["usable"] if rec else 0},
            "resource": {"id": res.id, "name": res.name, "unit": res.unit, "cold_chain": res.cold_chain, "controlled": True},
            "need": need, "eligible": [], "rejected": [], "plan": [], "covered": 0,
            "escalation": {"uncovered_qty": need, "network_shortfall": need, "facilities_affected": [rec_fac.name],
                           "controlled": True,
                           "message": (f"{res.name} is a NAFDAC-controlled medicine. StockBridge never matches controlled "
                                       "medicines between facilities: order through the licensed supply channel and "
                                       "follow the Controlled Medicines Regulations.")},
        }

    eligible, rejected = [], []
    for fid, f in facilities.items():
        if fid == recipient_id:
            continue
        for rid in group:
            d = idx.get((fid, rid))
            if not d or (d["usable"] <= 0 and d["expired_on_shelf"] <= 0):
                continue
            km, minutes = travel(f, rec_fac)
            checks = []

            def check(name, ok, detail, severity="block"):
                checks.append({"name": name, "passed": bool(ok), "detail": detail, "severity": severity})

            lic_ok = f.verified and f.pcn_valid_until is not None and f.pcn_valid_until >= date.today()
            check("Licensed premises", lic_ok,
                  f"PCN premises registration {f.pcn_reg_no} valid to {f.pcn_valid_until}" if lic_ok else
                  f"PCN premises registration {f.pcn_reg_no} lapsed on {f.pcn_valid_until}: cannot supply"
                  if f.pcn_valid_until else "Facility not yet verified")
            check("Usable stock", d["usable"] > 0,
                  f"{d['transferable_band']} units shareable" if d["usable"] > 0 else "Only expired stock on shelf")
            check("Donor keeps its reserve", d["transferable"] > 0,
                  f"Can release up to {d['transferable']} after keeping {C.PROTECTION_DAYS + C.SAFETY_DAYS} days of own demand"
                  if d["transferable"] > 0 else
                  f"Needs all {d['usable']} for its own demand ({d['daily_demand']}/day, {d['days_of_stock']} days of stock)")

            # Shelf life: recipient must be able to consume what it gets before expiry.
            shelf_ok_qty = 0
            for lot in d["lots"]:
                absorb = max(0, int(rate_r * max(lot["days_left"] - 2, 0)) - (rec["usable"] if rec else 0))
                shelf_ok_qty += min(lot["qty"], absorb)
            check("Usable before expiry", shelf_ok_qty > 0,
                  f"{shelf_ok_qty} units can be used by the recipient before expiry" if shelf_ok_qty > 0
                  else "Recipient could not use this stock before it expires")

            if res.cold_chain:
                cc_ok = f.cold_chain and rec_fac.cold_chain and minutes <= C.MAX_COLD_CHAIN_TRAVEL_MIN
                why = ("Cold chain at both ends, " + f"{minutes} min transit") if cc_ok else (
                    "Donor has no verified cold storage" if not f.cold_chain else
                    "Recipient has no verified cold storage" if not rec_fac.cold_chain else
                    f"{minutes} min transit exceeds {C.MAX_COLD_CHAIN_TRAVEL_MIN} min cold-chain limit")
                check("Cold chain", cc_ok, why)

            conf = d["confidence"]
            if conf < C.CONFIDENCE_REJECT:
                check("Data freshness", False, f"Last counted {d['days_since_count']:.0f} days ago — too stale to rely on")
            elif conf < C.CONFIDENCE_VERIFY:
                check("Data freshness", True, f"Counted {d['days_since_count']:.0f} days ago — donor must re-count on approval", "warn")
            else:
                check("Data freshness", True, f"Counted {d['days_since_count']:.0f} days ago")

            check("Reachable", minutes <= C.MAX_TRAVEL_MIN, f"{km} km by road, ~{minutes} min")

            offer = min(need, d["transferable"], shelf_ok_qty)
            cand = {
                "facility_id": fid, "facility": f.name, "kind": f.kind, "resource_id": rid,
                "lat": f.lat, "lon": f.lon, "km": km, "travel_min": minutes,
                "confidence": conf, "transferable_band": d["transferable_band"],
                "expiry_at_risk": d["expiry_at_risk"], "checks": checks, "offer": max(offer, 0),
            }
            failed = [c for c in checks if not c["passed"]]
            if failed or offer <= 0:
                cand["reason"] = failed[0]["detail"] if failed else "Nothing left to offer"
                cand["failed_check"] = failed[0]["name"] if failed else "Offer"
                rejected.append(cand)
                continue
            rescue_units = min(offer, d["expiry_at_risk"])
            w = C.MATCH_WEIGHTS
            parts = {
                "coverage": offer / need,
                "confidence": conf,
                "delivery": max(0.0, 1 - minutes / C.MAX_TRAVEL_MIN),
                "rescue": rescue_units / offer,
            }
            cand["score"] = round(100 * sum(w[k] * v for k, v in parts.items()), 1)
            cand["score_parts"] = {k: round(v, 2) for k, v in parts.items()}
            cand["rescue_units"] = rescue_units
            cand["reason_type"] = "expiry_rescue" if rescue_units > 0 else "shortage"
            cand["needs_verification"] = conf < C.CONFIDENCE_VERIFY
            eligible.append(cand)

    eligible.sort(key=lambda c: -c["score"])
    rejected.sort(key=lambda c: c["km"])

    plan, remaining = [], need
    for c in eligible:
        if remaining <= 0:
            break
        take = min(c["offer"], remaining)
        plan.append({"facility_id": c["facility_id"], "facility": c["facility"], "qty": take})
        remaining -= take

    escalation = None
    if remaining > 0:
        net_short = sum(r["shortfall"] for r in snap["rows"] if r["resource_id"] in group)
        affected = [r["facility"] for r in snap["rows"] if r["resource_id"] in group and r["status"] in ("critical", "at_risk")]
        escalation = {
            "uncovered_qty": remaining,
            "network_shortfall": net_short,
            "facilities_affected": affected,
            "message": (f"The network cannot cover {remaining} {res.unit}(s) of {res.name}. "
                        f"Network-wide shortfall is {net_short}; {len(affected)} facilities are at risk. "
                        "Escalate a consolidated order to the State Central Medical Store instead of "
                        f"{len(affected) or 1} separate emergency purchases."),
        }

    return {
        "recipient": {"facility_id": recipient_id, "facility": rec_fac.name, "lat": rec_fac.lat, "lon": rec_fac.lon,
                      "status": rec["status"] if rec else "unknown", "daily_demand": rate_r,
                      "days_of_stock": rec["days_of_stock"] if rec else None,
                      "usable": rec["usable"] if rec else 0},
        "resource": {"id": res.id, "name": res.name, "unit": res.unit, "cold_chain": res.cold_chain, "controlled": False},
        "need": need, "eligible": eligible, "rejected": rejected, "plan": plan,
        "covered": need - max(remaining, 0), "escalation": escalation,
    }


def opportunities(snap: dict) -> list[dict]:
    """Proactive pairing: every shortage that the network can cover, highlighting expiry rescues."""
    out = []
    for r in snap["rows"]:
        if r["status"] not in ("critical", "at_risk") or r["shortfall"] <= 0:
            continue
        m = find_matches(snap, r["facility_id"], r["resource_id"])
        top = m["eligible"][0] if m["eligible"] else None
        out.append({
            "recipient_id": r["facility_id"], "recipient": r["facility"], "resource_id": r["resource_id"],
            "resource": r["resource"], "status": r["status"], "days_of_stock": r["days_of_stock"],
            "need": m["need"], "donor_id": top["facility_id"] if top else None,
            "donor": top["facility"] if top else None, "offer": top["offer"] if top else 0,
            "score": top["score"] if top else None, "rescue_units": top["rescue_units"] if top else 0,
            "type": (top["reason_type"] if top else "escalate"),
            "value_rescued": round((top["rescue_units"] if top else 0) * snap["resources"][r["resource_id"]].unit_cost_ngn),
        })
    # Collapse unmatchable shortages of the same item into one consolidated escalation
    matched = [o for o in out if o["donor_id"]]
    esc: dict[str, dict] = {}
    for o in out:
        if o["donor_id"]:
            continue
        e = esc.setdefault(o["resource_id"], {**o, "recipient": "", "recipient_id": None, "facilities": [], "need": 0})
        e["facilities"].append({"facility_id": o["recipient_id"], "facility": o["recipient"], "need": o["need"]})
        e["need"] += o["need"]
        e["days_of_stock"] = min(e["days_of_stock"], o["days_of_stock"])
    for e in esc.values():
        e["recipient"] = f"{len(e['facilities'])} facilities"
        e["recipient_id"] = e["facilities"][0]["facility_id"]
    order = {"critical": 0, "at_risk": 1}
    matched.sort(key=lambda o: (order[o["status"]], -(o["score"] or 0)))
    return matched + list(esc.values())
