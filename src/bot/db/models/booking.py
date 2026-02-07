from __future__ import annotations
import datetime as dt
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    Time,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.bot.db.base import Base


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        Index(
            "idx_no_overlap",
            "master_id",
            "booking_date",
            "start_time",
            unique=True,
            postgresql_where="status IN ('confirmed', 'in_progress', 'pending_payment')",
        ),
        Index("idx_bookings_master_date", "master_id", "booking_date"),
        Index("idx_bookings_status", "status"),
    )

    master_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("masters.id"), nullable=False
    )
    client_user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id"), nullable=False, index=True
    )
    service_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("services.id"), nullable=False
    )
    booking_date: Mapped[dt.date] = mapped_column(Date, nullable=False)
    start_time: Mapped[dt.time] = mapped_column(Time, nullable=False)
    end_time: Mapped[dt.time] = mapped_column(Time, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending_payment")
    client_note: Mapped[Optional[str]] = mapped_column(Text)
    master_note: Mapped[Optional[str]] = mapped_column(Text)
    price_snapshot: Mapped[Optional[int]] = mapped_column(BigInteger)  # tiyin
    deposit_snapshot: Mapped[Optional[int]] = mapped_column(BigInteger)  # tiyin
    cancelled_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime(timezone=True))
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text)
    reminder_24h_sent: Mapped[bool] = mapped_column(Boolean, default=False)
    reminder_1h_sent: Mapped[bool] = mapped_column(Boolean, default=False)

    master: Mapped["Master"] = relationship(back_populates="bookings")  # type: ignore[name-defined]  # noqa: F821
    client: Mapped["User"] = relationship(lazy="selectin")  # type: ignore[name-defined]  # noqa: F821
    service: Mapped["Service"] = relationship(lazy="selectin")  # type: ignore[name-defined]  # noqa: F821
    payments: Mapped[list["Payment"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="booking", lazy="selectin"
    )
