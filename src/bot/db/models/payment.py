from __future__ import annotations
import datetime as dt
from typing import Optional

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.bot.db.base import Base


class Payment(Base):
    __tablename__ = "payments"

    booking_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("bookings.id"), index=True
    )
    subscription_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("subscriptions.id")
    )
    payer_user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id"), nullable=False, index=True
    )
    amount: Mapped[int] = mapped_column(BigInteger, nullable=False)  # tiyin
    currency: Mapped[str] = mapped_column(String(3), default="UZS")
    payment_type: Mapped[str] = mapped_column(String(30), nullable=False)
    provider: Mapped[str] = mapped_column(String(30), nullable=False)
    provider_payment_id: Mapped[Optional[str]] = mapped_column(String(255))
    telegram_payment_charge_id: Mapped[Optional[str]] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending")
    refund_amount: Mapped[int] = mapped_column(BigInteger, default=0)
    refund_reason: Mapped[Optional[str]] = mapped_column(Text)
    refunded_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime(timezone=True))
    metadata_: Mapped[Optional[dict[str, object]]] = mapped_column("metadata", JSONB)

    booking: Mapped[Optional["Booking"]] = relationship(back_populates="payments")  # type: ignore[name-defined]  # noqa: F821
    subscription: Mapped[Optional["Subscription"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="payments"
    )
