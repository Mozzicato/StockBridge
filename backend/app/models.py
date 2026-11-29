"""StockBridge data model.

The core idea: stock quantities are never stored or edited directly. Every business
event (a delivery, an issue to a ward, a transfer dispatch...) is an `Event` made of
`Posting` rows. Postings move quantity between *buckets* and every event's postings
sum to zero — double-entry bookkeeping for physical stock.

Buckets
  on_hand     usable stock physically in a facility store
  reserved    on_hand promised to an approved transfer (cannot be issued twice)
  in_transit  dispatched, not yet received (owned by the donor until receipt)
  supplier    external source (receipts come from here; goes negative)
  consumed    issued to wards/departments (consumption proxy)
  expired     written off at expiry  -> waste
  damaged     written off as damaged -> waste
  loss        transfer shortfall found at receipt
  variance    stock-count corrections
"""
from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base

BUCKETS = (
    "on_hand", "reserved", "in_transit", "supplier", "consumed",
    "expired", "damaged", "loss", "variance",
)


class Facility(Base):
    __tablename__ = "facilities"
    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(16))  # public | private | phc
    area: Mapped[str] = mapped_column(String(60))
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    cold_chain: Mapped[bool] = mapped_column(Boolean, default=True)
    verified: Mapped[bool] = mapped_column(Boolean, default=True)
    # What the facility exposes to the network: exact quantities stay private,
    # the network only sees availability bands.
    share_policy: Mapped[str] = mapped_column(String(16), default="bands")
    # Pharmacy Council of Nigeria premises registration (FMoH distribution guidelines require it)
    pcn_reg_no: Mapped[str] = mapped_column(String(32), default="")
    pcn_valid_until: Mapped[date | None] = mapped_column(Date, nullable=True)


class Resource(Base):
    __tablename__ = "resources"
    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(16))  # medicine | consumable
    unit: Mapped[str] = mapped_column(String(24))
    unit_cost_ngn: Mapped[float] = mapped_column(Float)
    cold_chain: Mapped[bool] = mapped_column(Boolean, default=False)
    waste_kg_per_unit: Mapped[float] = mapped_column(Float, default=0.01)
    equivalence_group: Mapped[str] = mapped_column(String(32))
    critical: Mapped[bool] = mapped_column(Boolean, default=False)
    lead_time_days: Mapped[int] = mapped_column(Integer, default=14)
    keywords: Mapped[str] = mapped_column(String(200), default="")
    # NAFDAC-controlled medicines are never redistributed peer-to-peer
    controlled: Mapped[bool] = mapped_column(Boolean, default=False)


class Batch(Base):
    """A manufacturer lot. Not tied to a facility — postings say where units are,
    so a lot stays traceable as it moves through the network."""
    __tablename__ = "batches"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    resource_id: Mapped[str] = mapped_column(ForeignKey("resources.id"), index=True)
    batch_no: Mapped[str] = mapped_column(String(40))
    expiry_date: Mapped[date] = mapped_column(Date)


class Event(Base):
    __tablename__ = "events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    type: Mapped[str] = mapped_column(String(24), index=True)
    idempotency_key: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    facility_id: Mapped[str | None] = mapped_column(ForeignKey("facilities.id"), nullable=True, index=True)
    resource_id: Mapped[str | None] = mapped_column(String(16), nullable=True, index=True)
    actor: Mapped[str] = mapped_column(String(60), default="system")
    source: Mapped[str] = mapped_column(String(16), default="manual")  # manual|whatsapp|photo|import|sync|system
    reference: Mapped[str | None] = mapped_column(String(60), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime)
    reverses_event_id: Mapped[str | None] = mapped_column(String(36), nullable=True)


class Posting(Base):
    __tablename__ = "postings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(ForeignKey("events.id"), index=True)
    facility_id: Mapped[str | None] = mapped_column(String(16), nullable=True, index=True)
    resource_id: Mapped[str] = mapped_column(String(16), index=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey("batches.id"), index=True)
    bucket: Mapped[str] = mapped_column(String(16), index=True)
    qty: Mapped[int] = mapped_column(Integer)
    occurred_at: Mapped[datetime] = mapped_column(DateTime, index=True)


class StockCount(Base):
    __tablename__ = "stock_counts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    facility_id: Mapped[str] = mapped_column(String(16), index=True)
    resource_id: Mapped[str] = mapped_column(String(16), index=True)
    counted_qty: Mapped[int] = mapped_column(Integer)
    system_qty: Mapped[int] = mapped_column(Integer)
    actor: Mapped[str] = mapped_column(String(60))
    counted_at: Mapped[datetime] = mapped_column(DateTime, index=True)


class UnmetRequest(Base):
    """Demand the store could not serve. Without it, stockouts hide true demand."""
    __tablename__ = "unmet_requests"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    facility_id: Mapped[str] = mapped_column(String(16), index=True)
    resource_id: Mapped[str] = mapped_column(String(16), index=True)
    qty: Mapped[int] = mapped_column(Integer)
    department: Mapped[str] = mapped_column(String(40), default="")
    at: Mapped[datetime] = mapped_column(DateTime)


class ExpectedReceipt(Base):
    __tablename__ = "expected_receipts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    facility_id: Mapped[str] = mapped_column(String(16), index=True)
    resource_id: Mapped[str] = mapped_column(String(16), index=True)
    qty: Mapped[int] = mapped_column(Integer)
    eta: Mapped[date] = mapped_column(Date)
    reference: Mapped[str] = mapped_column(String(40), default="")


class Transfer(Base):
    __tablename__ = "transfers"
    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    resource_id: Mapped[str] = mapped_column(String(16))
    from_facility: Mapped[str] = mapped_column(String(16))
    to_facility: Mapped[str] = mapped_column(String(16))
    qty_requested: Mapped[int] = mapped_column(Integer)
    qty_reserved: Mapped[int] = mapped_column(Integer, default=0)
    qty_received: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(16), default="REQUESTED")
    reason: Mapped[str] = mapped_column(String(16), default="shortage")  # shortage | expiry_rescue
    match_score: Mapped[float] = mapped_column(Float, default=0)
    travel_min: Mapped[float] = mapped_column(Float, default=0)
    allocations: Mapped[list] = mapped_column(JSON, default=list)  # [{batch_id, qty}]
    history: Mapped[list] = mapped_column(JSON, default=list)  # [{status, at, actor, note}]
    impact: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime)


class CaptureDraft(Base):
    __tablename__ = "capture_drafts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    facility_id: Mapped[str] = mapped_column(String(16))
    channel: Mapped[str] = mapped_column(String(16))  # whatsapp | photo
    input_text: Mapped[str] = mapped_column(Text, default="")
    extracted: Mapped[dict] = mapped_column(JSON, default=dict)
    engine: Mapped[str] = mapped_column(String(40), default="")
    status: Mapped[str] = mapped_column(String(16), default="pending")
    event_ids: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    at: Mapped[datetime] = mapped_column(DateTime, index=True)
    actor: Mapped[str] = mapped_column(String(60))
    role: Mapped[str] = mapped_column(String(24))
    facility_id: Mapped[str | None] = mapped_column(String(16), nullable=True)
    action: Mapped[str] = mapped_column(String(40))
    entity: Mapped[str] = mapped_column(String(60))
    detail: Mapped[str] = mapped_column(Text, default="")
