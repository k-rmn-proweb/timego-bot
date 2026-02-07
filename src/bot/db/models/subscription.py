from __future__ import annotations
import datetime as dt
from typing import Optional

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.bot.db.base import Base


class SubscriptionPlan(Base):
    __tablename__ = "subscription_plans"

    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    price_monthly: Mapped[int] = mapped_column(BigInteger, nullable=False)  # tiyin, 0 for free
    price_yearly: Mapped[Optional[int]] = mapped_column(BigInteger)
    max_services: Mapped[int] = mapped_column(Integer, nullable=False)  # -1 = unlimited
    max_bookings_per_month: Mapped[int] = mapped_column(Integer, nullable=False)  # -1 = unlimited
    features: Mapped[Optional[dict[str, bool]]] = mapped_column(JSONB)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    subscriptions: Mapped[list["Subscription"]] = relationship(
        back_populates="plan", lazy="selectin"
    )


class Subscription(Base):
    __tablename__ = "subscriptions"

    master_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("masters.id"), nullable=False, index=True
    )
    plan_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("subscription_plans.id"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="active")
    billing_period: Mapped[str] = mapped_column(String(10), nullable=False, default="monthly")
    current_period_start: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    current_period_end: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    auto_renew: Mapped[bool] = mapped_column(Boolean, default=True)

    master: Mapped["Master"] = relationship(back_populates="subscriptions")  # type: ignore[name-defined]  # noqa: F821
    plan: Mapped["SubscriptionPlan"] = relationship(back_populates="subscriptions")
    payments: Mapped[list["Payment"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="subscription", lazy="selectin"
    )
