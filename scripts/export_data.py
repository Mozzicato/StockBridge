"""Export the simulated dataset and simulation results to data/ as CSV.

    cd backend && python ../scripts/export_data.py
"""
import csv
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/export.db"
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import select  # noqa: E402

from app.db import SessionLocal  # noqa: E402
from app.engines.analytics import snapshot  # noqa: E402
from app.engines.simulate import compare, compare_many  # noqa: E402
from app.models import (Batch, Event, ExpectedReceipt, Facility, Posting, Resource, StockCount,  # noqa: E402
                        UnmetRequest)
from app.seed import seed  # noqa: E402

OUT = ROOT / "data"
OUT.mkdir(exist_ok=True)


def dump(name, rows, fields):
    with open(OUT / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: r[k] if isinstance(r, dict) else getattr(r, k) for k in fields})
    print(f"{name}.csv", len(rows))


seed()
db = SessionLocal()
for model, name in [(Facility, "facilities"), (Resource, "resources"), (Batch, "batches"), (Event, "events"),
                    (Posting, "postings"), (StockCount, "stock_counts"), (ExpectedReceipt, "expected_receipts"),
                    (UnmetRequest, "unmet_requests")]:
    rows = db.scalars(select(model)).all()
    dump(name, rows, [c.name for c in model.__table__.columns])

snap = snapshot(db)
fields = [k for k in snap["rows"][0] if k not in ("lots", "demand_series")]
dump("network_snapshot", snap["rows"], fields)

c = compare(42)
daily = [{"policy": p, **row} for p in ("baseline", "stockbridge") for row in c[p]["series"]]
dump("simulation_daily", daily, ["policy", "day", "stockout_days", "expired_value", "unmet_units", "emergency_purchases"])
summary = [{"policy": p, **c[p]["metrics"]} for p in ("baseline", "stockbridge")]
dump("simulation_summary", summary, list(summary[0].keys()))
rob = compare_many()
dump("simulation_robustness", [{"metric": k, **v} for k, v in rob.items()], ["metric", "mean", "min", "max"])
