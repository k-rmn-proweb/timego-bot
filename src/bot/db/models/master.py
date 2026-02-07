from __future__ import annotations
from typing import Optional

from sqlalchemy import BigInteger, Boolean, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.bot.db.base import Base


class Master(Base):
    __tablename__ = "masters"

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    avatar_file_id: Mapped[Optional[str]] = mapped_column(String(255))
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    timezone: Mapped[str] = mapped_column(String(50), default="Asia/Tashkent")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_approved: Mapped[bool] = mapped_column(Boolean, default=False)
    location: Mapped[Optional[str]] = mapped_column(String(255))
    latitude: Mapped[Optional[float]] = mapped_column(Float)
    longitude: Mapped[Optional[float]] = mapped_column(Float)
    is_onboarded: Mapped[bool] = mapped_column(Boolean, default=False)
    emergency_cancel_count: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")

    user: Mapped["User"] = relationship(back_populates="master", lazy="selectin")  # type: ignore[name-defined]  # noqa: F821
    services: Mapped[list["Service"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="master", lazy="selectin"
    )
    schedule_templates: Mapped[list["ScheduleTemplate"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="master", lazy="selectin"
    )
    schedule_exceptions: Mapped[list["ScheduleException"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="master", lazy="selectin"
    )
    bookings: Mapped[list["Booking"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="master", lazy="selectin"
    )
    subscriptions: Mapped[list["Subscription"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="master", lazy="selectin"
    )
