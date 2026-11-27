from datetime import datetime

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base, utcnow


class Stock(Base):
    __tablename__ = "stocks"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    carbon: Mapped[int] = mapped_column(default=0)
    terra: Mapped[int] = mapped_column(default=0)
    ochre: Mapped[int] = mapped_column(default=0)
    ivory: Mapped[int] = mapped_column(default=0)
    updated_by: Mapped[str] = mapped_column(String(160))
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)
