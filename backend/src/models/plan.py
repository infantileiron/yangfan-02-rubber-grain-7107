from datetime import datetime

from sqlalchemy import JSON, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base, new_id, utcnow


class Plan(Base):
    __tablename__ = "plans"
    __table_args__ = (UniqueConstraint("run_id", "version", name="one_version_per_run"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"), index=True)
    version: Mapped[int]
    tolerance: Mapped[float]
    allocations: Mapped[dict] = mapped_column(JSON)
    deferred: Mapped[list] = mapped_column(JSON)
    deviation: Mapped[float]
    notes: Mapped[list] = mapped_column(JSON)
    actor: Mapped[str] = mapped_column(String(160))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class Confirmation(Base):
    __tablename__ = "confirmations"
    __table_args__ = (
        UniqueConstraint("plan_id", "sample_id", name="one_pickup_per_order"),
        UniqueConstraint("request_key", name="one_pickup_per_request"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    plan_id: Mapped[str] = mapped_column(ForeignKey("plans.id"), index=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"), index=True)
    line: Mapped[int]
    sample_id: Mapped[str] = mapped_column(String(120))
    grams: Mapped[list] = mapped_column(JSON)
    request_key: Mapped[str] = mapped_column(String(120))
    actor: Mapped[str] = mapped_column(String(160))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
