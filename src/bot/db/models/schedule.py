from __future__ import annotations
import datetime as dt
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.bot.db.base import Base


class ScheduleTemplate(Base):
    __tablename__ = "schedule_templates"
    __table_args__ = (
        CheckConstraint("day_of_week >= 0 AND day_of_week <= 6", name="chk_day"),
        CheckConstraint("start_time != end_time", name="chk_times"),
        UniqueConstraint("master_id", "day_of_week", name="uq_master_day"),
    )

    master_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("masters.id", ondelete="CASCADE"), nullable=False, index=True
    )
    day_of_week: Mapped[int] = mapped_column(SmallInteger, nullable=False)  # 0=Mon, 6=Sun
    start_time: Mapped[dt.time] = mapped_column(Time, nullable=False)
    end_time: Mapped[dt.time] = mapped_column(Time, nullable=False)
    is_working: Mapped[bool] = mapped_column(Boolean, default=True)

    master: Mapped["Master"] = relationship(back_populates="schedule_templates")  # type: ignore[name-defined]  # noqa: F821
    breaks: Mapped[list["ScheduleBreak"]] = relationship(
        back_populates="schedule", lazy="selectin", cascade="all, delete-orphan"
    )


class ScheduleBreak(Base):
    __tablename__ = "schedule_breaks"
    __table_args__ = (
        CheckConstraint("start_time < end_time", name="chk_break_times"),
    )

    schedule_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("schedule_templates.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    start_time: Mapped[dt.time] = mapped_column(Time, nullable=False)
    end_time: Mapped[dt.time] = mapped_column(Time, nullable=False)
    label: Mapped[Optional[str]] = mapped_column(String(100))

    schedule: Mapped["ScheduleTemplate"] = relationship(back_populates="breaks")


class ScheduleException(Base):
    __tablename__ = "schedule_exceptions"
    __table_args__ = (
        UniqueConstraint("master_id", "exception_date", name="uq_master_exception_date"),
    )

    master_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("masters.id", ondelete="CASCADE"), nullable=False, index=True
    )
    exception_date: Mapped[dt.date] = mapped_column(Date, nullable=False)
    is_day_off: Mapped[bool] = mapped_column(Boolean, default=True)
    start_time: Mapped[Optional[dt.time]] = mapped_column(Time)
    end_time: Mapped[Optional[dt.time]] = mapped_column(Time)
    reason: Mapped[Optional[str]] = mapped_column(String(255))

    master: Mapped["Master"] = relationship(back_populates="schedule_exceptions")  # type: ignore[name-defined]  # noqa: F821
