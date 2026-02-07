from __future__ import annotations
import datetime as dt

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.db.models.schedule import ScheduleBreak, ScheduleException, ScheduleTemplate
from src.bot.db.repositories.base import BaseRepository


class ScheduleRepository(BaseRepository[ScheduleTemplate]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, ScheduleTemplate)

    async def get_weekly_schedule(self, master_id: int) -> list[ScheduleTemplate]:
        result = await self.session.execute(
            select(ScheduleTemplate)
            .where(ScheduleTemplate.master_id == master_id)
            .order_by(ScheduleTemplate.day_of_week)
        )
        return list(result.scalars().all())

    async def upsert_day(
        self,
        master_id: int,
        day_of_week: int,
        start_time: dt.time,
        end_time: dt.time,
        is_working: bool = True,
    ) -> ScheduleTemplate:
        result = await self.session.execute(
            select(ScheduleTemplate).where(
                ScheduleTemplate.master_id == master_id,
                ScheduleTemplate.day_of_week == day_of_week,
            )
        )
        template = result.scalar_one_or_none()
        if template:
            template.start_time = start_time
            template.end_time = end_time
            template.is_working = is_working
            await self.session.flush()
            return template
        return await self.create(
            master_id=master_id,
            day_of_week=day_of_week,
            start_time=start_time,
            end_time=end_time,
            is_working=is_working,
        )

    async def toggle_day(self, master_id: int, day_of_week: int) -> bool:
        """Toggle working day. Returns new is_working state."""
        result = await self.session.execute(
            select(ScheduleTemplate).where(
                ScheduleTemplate.master_id == master_id,
                ScheduleTemplate.day_of_week == day_of_week,
            )
        )
        template = result.scalar_one_or_none()
        if template:
            template.is_working = not template.is_working
            await self.session.flush()
            return template.is_working
        return False

    async def add_break(
        self,
        schedule_id: int,
        start_time: dt.time,
        end_time: dt.time,
        label: str | None = None,
    ) -> ScheduleBreak:
        brk = ScheduleBreak(
            schedule_id=schedule_id,
            start_time=start_time,
            end_time=end_time,
            label=label,
        )
        self.session.add(brk)
        await self.session.flush()
        return brk

    async def remove_break(self, break_id: int) -> None:
        await self.session.execute(
            delete(ScheduleBreak).where(ScheduleBreak.id == break_id)
        )

    async def get_day_template(
        self, master_id: int, day_of_week: int
    ) -> ScheduleTemplate | None:
        result = await self.session.execute(
            select(ScheduleTemplate).where(
                ScheduleTemplate.master_id == master_id,
                ScheduleTemplate.day_of_week == day_of_week,
            )
        )
        return result.scalar_one_or_none()


class ScheduleExceptionRepository(BaseRepository[ScheduleException]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, ScheduleException)

    async def get_for_date(
        self, master_id: int, target_date: dt.date
    ) -> ScheduleException | None:
        result = await self.session.execute(
            select(ScheduleException).where(
                ScheduleException.master_id == master_id,
                ScheduleException.exception_date == target_date,
            )
        )
        return result.scalar_one_or_none()

    async def get_range(
        self, master_id: int, date_from: dt.date, date_to: dt.date
    ) -> list[ScheduleException]:
        result = await self.session.execute(
            select(ScheduleException)
            .where(
                ScheduleException.master_id == master_id,
                ScheduleException.exception_date >= date_from,
                ScheduleException.exception_date <= date_to,
            )
            .order_by(ScheduleException.exception_date)
        )
        return list(result.scalars().all())

    async def add_exception(
        self,
        master_id: int,
        exception_date: dt.date,
        is_day_off: bool = True,
        start_time: dt.time | None = None,
        end_time: dt.time | None = None,
        reason: str | None = None,
    ) -> ScheduleException:
        return await self.create(
            master_id=master_id,
            exception_date=exception_date,
            is_day_off=is_day_off,
            start_time=start_time,
            end_time=end_time,
            reason=reason,
        )
