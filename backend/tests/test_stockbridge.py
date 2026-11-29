"""The scenarios from the design doc's 'tests that would convince me' table, plus matching and access control."""
from datetime import date, timedelta

from conftest import as_

SK_SUR = as_("storekeeper", "SUR")
PH_YAB = as_("pharmacist", "YAB")
SK_YAB = as_("storekeeper", "YAB")
COORD = as_("coordinator")


def usable(client, fac, res, h):
    rows = client.get(f"/api/facilities/{fac}/stock", headers=h).json()["rows"]
    return next(r for r in rows if r["resource_id"] == res)["usable"]


def receive(client, qty, key=None, h=SK_SUR):
    exp = (date.today() + timedelta(days=200)).isoformat()
    return client.post("/api/inventory/receive", headers=h, json={
        "facility_id": "SUR", "resource_id": "AMX", "qty": qty, "batch_no": "T-1", "expiry_date": exp,
        "idempotency_key": key})


def test_receive_increases_balance(client):
    before = usable(client, "SUR", "AMX", SK_SUR)
    assert receive(client, 100).json()["status"] == "ok"
    assert usable(client, "SUR", "AMX", SK_SUR) == before + 100


def test_issue_decreases_balance(client):
    before = usable(client, "SUR", "AMX", SK_SUR)
    r = client.post("/api/inventory/issue", headers=SK_SUR,
                    json={"facility_id": "SUR", "resource_id": "AMX", "qty": 20, "department": "Maternity"})
    assert r.json()["status"] == "ok"
    assert usable(client, "SUR", "AMX", SK_SUR) == before - 20


def test_duplicate_transaction_prevented(client):
    before = usable(client, "SUR", "AMX", SK_SUR)
    receive(client, 50, key="dup-1")
    assert receive(client, 50, key="dup-1").json()["status"] == "duplicate"
    assert usable(client, "SUR", "AMX", SK_SUR) == before + 50


def test_offline_queue_syncs_and_dedupes(client):
    before = usable(client, "SUR", "AMX", SK_SUR)
    item = {"kind": "issue", "op": {"facility_id": "SUR", "resource_id": "AMX", "qty": 5, "department": "OPD",
                                    "idempotency_key": "offline-1", "occurred_at": "2026-01-01T10:00:00"}}
    r1 = client.post("/api/sync", headers=SK_SUR, json=[item]).json()["results"][0]
    r2 = client.post("/api/sync", headers=SK_SUR, json=[item]).json()["results"][0]
    assert (r1["status"], r2["status"]) == ("ok", "duplicate")
    assert usable(client, "SUR", "AMX", SK_SUR) == before - 5


def test_two_users_issue_same_limited_stock_conflict(client):
    have = usable(client, "SUR", "OXY", SK_SUR)
    ops = [{"kind": "issue", "op": {"facility_id": "SUR", "resource_id": "OXY", "qty": have, "idempotency_key": k}}
           for k in ("phone-a", "phone-b")]
    res = client.post("/api/sync", headers=SK_SUR, json=ops).json()["results"]
    assert [r["status"] for r in res] == ["ok", "conflict"]
    assert usable(client, "SUR", "OXY", SK_SUR) == 0


def _match(client, rec="SUR", res="OXY"):
    return client.get(f"/api/match?recipient={rec}&resource={res}", headers=COORD).json()


def test_donor_below_safety_reserve_blocked(client):
    m = _match(client)
    ikj = next(c for c in m["rejected"] if c["facility_id"] == "IKJ")
    assert ikj["failed_check"] == "Donor keeps its reserve"


def test_stale_record_rejected(client):
    apa = next(c for c in _match(client)["rejected"] if c["facility_id"] == "APA")
    assert apa["failed_check"] == "Data freshness"


def test_cold_chain_enforced(client):
    rej = {c["facility_id"]: c["failed_check"] for c in _match(client)["rejected"]}
    assert rej["AJE"] == "Cold chain"  # no cold storage
    assert rej["IKD"] == "Cold chain"  # too far for a cold-chain run


def test_expiry_rescue_ranked_first(client):
    top = _match(client)["eligible"][0]
    assert top["facility_id"] == "YAB" and top["reason_type"] == "expiry_rescue"


def test_network_cannot_fulfil_escalates(client):
    m = _match(client, "IKJ", "RDT")
    assert m["eligible"] == [] and m["escalation"]["uncovered_qty"] > 0


def test_lapsed_pharmacy_licence_rejected(client):
    epe = next(c for c in _match(client)["rejected"] if c["facility_id"] == "EPE")
    assert epe["failed_check"] == "Licensed premises"


def test_controlled_medicine_never_matched_or_transferred(client):
    m = _match(client, "SUR", "PTH")
    assert m["eligible"] == [] and m["escalation"]["controlled"]
    r = client.post("/api/transfers", headers=SK_SUR,
                    json={"recipient_id": "SUR", "donor_id": "IKJ", "resource_id": "PTH", "qty": 5})
    assert r.status_code == 400


def test_expired_batch_never_usable(client):
    exp = (date.today() - timedelta(days=1)).isoformat()
    client.post("/api/inventory/receive", headers=SK_SUR, json={
        "facility_id": "SUR", "resource_id": "MIS", "qty": 999, "batch_no": "OLD", "expiry_date": exp})
    rows = client.get("/api/facilities/SUR/stock", headers=SK_SUR).json()["rows"]
    mis = next(r for r in rows if r["resource_id"] == "MIS")
    assert mis["expired_on_shelf"] >= 999 and all(l["batch_no"] != "OLD" for l in mis["lots"])


def _request(client, qty=100):
    r = client.post("/api/transfers", headers=SK_SUR,
                    json={"recipient_id": "SUR", "donor_id": "YAB", "resource_id": "OXY", "qty": qty})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def test_rejected_transfer_keeps_donor_stock(client):
    before = usable(client, "YAB", "OXY", SK_YAB)
    tid = _request(client)
    client.post(f"/api/transfers/{tid}/reject", headers=PH_YAB, json={"note": "no"})
    assert usable(client, "YAB", "OXY", SK_YAB) == before


def test_full_transfer_lifecycle_reconciles(client):
    yab0, sur0 = usable(client, "YAB", "OXY", SK_YAB), usable(client, "SUR", "OXY", SK_SUR)
    tid = _request(client, 100)
    t = client.post(f"/api/transfers/{tid}/approve", headers=PH_YAB, json={}).json()
    assert t["status"] == "RESERVED" and usable(client, "YAB", "OXY", SK_YAB) == yab0 - 100
    # cold chain must be confirmed before dispatch
    assert client.post(f"/api/transfers/{tid}/dispatch", headers=SK_YAB, json={}).status_code == 400
    t = client.post(f"/api/transfers/{tid}/dispatch", headers=SK_YAB, json={"cold_chain_confirmed": True}).json()
    # in transit: not yet available at the recipient
    assert t["status"] == "DISPATCHED" and usable(client, "SUR", "OXY", SK_SUR) == sur0
    t = client.post(f"/api/transfers/{tid}/receive", headers=SK_SUR, json={"qty_received": 100}).json()
    assert t["status"] == "COMPLETED"
    assert usable(client, "SUR", "OXY", SK_SUR) == sur0 + 100
    assert t["impact"]["rescued_units"] > 0
    assert client.get("/api/ledger/verify").json()["ok"]


def test_short_receipt_is_disputed_and_still_balances(client):
    tid = _request(client, 50)
    client.post(f"/api/transfers/{tid}/approve", headers=PH_YAB, json={})
    client.post(f"/api/transfers/{tid}/dispatch", headers=SK_YAB, json={"cold_chain_confirmed": True})
    t = client.post(f"/api/transfers/{tid}/receive", headers=SK_SUR, json={"qty_received": 47}).json()
    assert t["status"] == "DISPUTED"
    v = client.get("/api/ledger/verify").json()
    assert v["ok"] and v["network_sum"] == 0 and v["bucket_totals"]["loss"] == 3


def test_reservation_prevents_double_promise(client):
    tid = _request(client, 200)
    client.post(f"/api/transfers/{tid}/approve", headers=PH_YAB, json={})
    left = usable(client, "YAB", "OXY", SK_YAB)
    r = client.post("/api/inventory/issue", headers=SK_YAB,
                    json={"facility_id": "YAB", "resource_id": "OXY", "qty": left + 1})
    assert r.status_code == 409


def test_uncertain_capture_requires_confirmation(client):
    before = usable(client, "SUR", "AMX", SK_SUR)
    d = client.post("/api/capture/text", headers=SK_SUR,
                    json={"facility_id": "SUR", "text": "gave 30 amoxicillin to maternity"}).json()
    assert d["status"] == "pending" and usable(client, "SUR", "AMX", SK_SUR) == before  # draft only
    r = client.post(f"/api/capture/{d['id']}/confirm", headers=SK_SUR,
                    json={"transactions": d["extracted"]["transactions"]}).json()
    assert r["results"][0]["status"] == "ok" and usable(client, "SUR", "AMX", SK_SUR) == before - 30


def test_access_control(client):
    # a Surulere storekeeper cannot touch Yaba's stock, approve Yaba's release, or read its ledger
    assert client.post("/api/inventory/issue", headers=SK_SUR,
                       json={"facility_id": "YAB", "resource_id": "OXY", "qty": 1}).status_code == 403
    tid = _request(client)
    assert client.post(f"/api/transfers/{tid}/approve", headers=SK_SUR, json={}).status_code == 403
    assert client.get("/api/facilities/YAB/stock", headers=SK_SUR).status_code == 403
    # network view shows other facilities only as bands, not exact quantities
    alerts = client.get("/api/network", headers=SK_SUR).json()["alerts"]
    other = next(a for a in alerts if a["facility_id"] != "SUR")
    assert "usable" not in other


def test_reversal_restores_balance(client):
    before = usable(client, "SUR", "AMX", SK_SUR)
    ev = receive(client, 40).json()["event_id"]
    r = client.post(f"/api/events/{ev}/reverse", headers=as_("pharmacist", "SUR"), json={"reason": "typo"})
    assert r.status_code == 200 and usable(client, "SUR", "AMX", SK_SUR) == before
