from __future__ import annotations

import datetime as dt

from sqlalchemy import and_, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.types import DateTime as SADateTime

from src.bot.constants import BookingStatus
from src.bot.db.models.booking import Booking
from src.bot.db.repositories.base import BaseRepository


class BookingRepository(BaseRepository[Booking]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, Booking)

    async def get_active_for_date(
        self, master_id: int, target_date: dt.date
    ) -> list[Booking]:
        """Get confirmed/pending bookings for a specific date."""
        active_statuses = [
            BookingStatus.CONFIRMED,
            BookingStatus.IN_PROGRESS,
            BookingStatus.PENDING_PAYMENT,
        ]
        result = await self.session.execute(
            select(Booking).where(
                Booking.master_id == master_id,
                Booking.booking_date == target_date,
                Booking.status.in_(active_statuses),
            )
        )
        return list(result.scalars().all())

    async def get_active_for_range(
        self, master_id: int, date_from: dt.date, date_to: dt.date
    ) -> list[Booking]:
        """Get confirmed/pending bookings for a date range."""
        active_statuses = [
            BookingStatus.CONFIRMED,
            BookingStatus.IN_PROGRESS,
            BookingStatus.PENDING_PAYMENT,
        ]
        result = await self.session.execute(
            select(Booking).where(
                Booking.master_id == master_id,
                Booking.booking_date >= date_from,
                Booking.booking_date <= date_to,
                Booking.status.in_(active_statuses),
            )
        )
        return list(result.scalars().all())

    async def get_master_bookings(
        self,
        master_id: int,
        date_from: dt.date | None = None,
        date_to: dt.date | None = None,
        status: str | None = None,
    ) -> list[Booking]:
        stmt = select(Booking).where(Booking.master_id == master_id)
        if date_from:
            stmt = stmt.where(Booking.booking_date >= date_from)
        if date_to:
            stmt = stmt.where(Booking.booking_date <= date_to)
        if status:
            stmt = stmt.where(Booking.status == status)
        stmt = stmt.order_by(Booking.booking_date, Booking.start_time)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_client_bookings(
        self, user_id: int, upcoming_only: bool = False
    ) -> list[Booking]:
        stmt = select(Booking).where(Booking.client_user_id == user_id)
        if upcoming_only:
            today = dt.date.today()
            stmt = stmt.where(
                Booking.booking_date >= today,
                Booking.status.in_([
                    BookingStatus.CONFIRMED,
                    BookingStatus.PENDING_PAYMENT,
                ]),
            )
        stmt = stmt.order_by(Booking.booking_date.desc(), Booking.start_time.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def create_booking(
        self,
        master_id: int,
        client_user_id: int,
        service_id: int,
        booking_date: dt.date,
        start_time: dt.time,
        end_time: dt.time,
        price_snapshot: int | None = None,
        deposit_snapshot: int | None = None,
        client_note: str | None = None,
        status: str = BookingStatus.PENDING_PAYMENT,
    ) -> Booking:
        return await self.create(
            master_id=master_id,
            client_user_id=client_user_id,
            service_id=service_id,
            booking_date=booking_date,
            start_time=start_time,
            end_time=end_time,
            price_snapshot=price_snapshot,
            deposit_snapshot=deposit_snapshot,
            client_note=client_note,
            status=status,
        )

    async def count_monthly(self, master_id: int) -> int:
        """Count bookings this month for subscription limit check."""
        today = dt.date.today()
        first_day = today.replace(day=1)
        result = await self.session.execute(
            select(func.count(Booking.id)).where(
                Booking.master_id == master_id,
                Booking.booking_date >= first_day,
                Booking.status.notin_([BookingStatus.EXPIRED]),
            )
        )
        return result.scalar_one()

    async def count_active_for_service(self, service_id: int) -> int:
        """Count active bookings for a service."""
        active_statuses = [
            BookingStatus.CONFIRMED,
            BookingStatus.IN_PROGRESS,
            BookingStatus.PENDING_PAYMENT,
        ]
        result = await self.session.execute(
            select(func.count(Booking.id)).where(
                Booking.service_id == service_id,
                Booking.status.in_(active_statuses),
            )
        )
        return result.scalar_one()

    async def get_master_booking_number(self, master_id: int, booking_id: int) -> int:
        """Get sequential booking number within a master's bookings."""
        result = await self.session.execute(
            select(func.count(Booking.id)).where(
                Booking.master_id == master_id,
                Booking.id <= booking_id,
            )
        )
        return result.scalar_one()

    async def has_overlap(
        self,
        master_id: int,
        booking_date: dt.date,
        start_time: dt.time,
        end_time: dt.time,
        exclude_booking_id: int | None = None,
    ) -> bool:
        """Check for overlapping bookings (concurrency protection)."""
        active_statuses = [
            BookingStatus.CONFIRMED,
            BookingStatus.IN_PROGRESS,
            BookingStatus.PENDING_PAYMENT,
        ]
        conditions = [
            Booking.master_id == master_id,
            Booking.booking_date == booking_date,
            Booking.status.in_(active_statuses),
            Booking.start_time < end_time,
            Booking.end_time > start_time,
        ]
        if exclude_booking_id:
            conditions.append(Booking.id != exclude_booking_id)

        result = await self.session.execute(
            select(func.count(Booking.id)).where(and_(*conditions))
        )
        return (result.scalar_one() or 0) > 0

    async def get_pending_reminders(
        self, now: dt.datetime, hours_before: int
    ) -> list[Booking]:
        """Get confirmed bookings needing a reminder for the given threshold.

        ``now`` must be a naive datetime in the server timezone (Asia/Tashkent).
        """
        flag_col = (
            Booking.reminder_24h_sent if hours_before >= 24 else Booking.reminder_1h_sent
        )
        booking_dt = cast(
            Booking.booking_date + Booking.start_time, SADateTime
        )
        deadline = now + dt.timedelta(hours=hours_before, minutes=5)

        stmt = (
            select(Booking)
            .options(selectinload(Booking.master))
            .where(
                Booking.status == BookingStatus.CONFIRMED,
                flag_col.is_(False),
                booking_dt > now,
                booking_dt <= deadline,
            )
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
