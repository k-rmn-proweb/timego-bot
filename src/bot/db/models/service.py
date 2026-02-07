from __future__ import annotations
from typing import Optional

from sqlalchemy import BigInteger, Boolean, CheckConstraint, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.bot.db.base import Base


class Service(Base):
    __tablename__ = "services"
    __table_args__ = (
        CheckConstraint("duration_minutes > 0 AND duration_minutes <= 480", name="chk_duration"),
        CheckConstraint(
            "(deposit_amount IS NULL AND deposit_percent IS NULL) "
            "OR (deposit_amount IS NOT NULL AND deposit_percent IS NULL) "
            "OR (deposit_amount IS NULL AND deposit_percent IS NOT NULL)",
            name="chk_deposit",
        ),
    )

    master_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("masters.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    price: Mapped[Optional[int]] = mapped_column(BigInteger)  # tiyin (UZS * 100)
    deposit_amount: Mapped[Optional[int]] = mapped_column(BigInteger)  # tiyin
    deposit_percent: Mapped[Optional[int]] = mapped_column(Integer)  # 1-100
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    master: Mapped["Master"] = relationship(back_populates="services")  # type: ignore[name-defined]  # noqa: F821
    cancellation_rules: Mapped[list["CancellationRule"]] = relationship(
        back_populates="service", lazy="selectin", cascade="all, delete-orphan"
    )


class CancellationRule(Base):
    __tablename__ = "cancellation_rules"
    __table_args__ = (
        CheckConstraint("refund_percent >= 0 AND refund_percent <= 100", name="chk_refund"),
        CheckConstraint("hours_before >= 0", name="chk_hours"),
    )

    service_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("services.id", ondelete="CASCADE"), nullable=False, index=True
    )
    hours_before: Mapped[int] = mapped_column(Integer, nullable=False)
    refund_percent: Mapped[int] = mapped_column(Integer, nullable=False)

    service: Mapped["Service"] = relationship(back_populates="cancellation_rules")
