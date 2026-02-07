from __future__ import annotations
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.db.models.service import CancellationRule, Service
from src.bot.db.repositories.base import BaseRepository


class ServiceRepository(BaseRepository[Service]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, Service)

    async def get_by_master(self, master_id: int, active_only: bool = True) -> list[Service]:
        stmt = select(Service).where(Service.master_id == master_id)
        if active_only:
            stmt = stmt.where(Service.is_active.is_(True))
        stmt = stmt.order_by(Service.sort_order, Service.id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_by_master(self, master_id: int) -> int:
        result = await self.session.execute(
            select(func.count(Service.id)).where(
                Service.master_id == master_id, Service.is_active.is_(True)
            )
        )
        return result.scalar_one()

    async def create_with_rules(
        self,
        master_id: int,
        name: str,
        duration_minutes: int,
        price: int | None = None,
        deposit_amount: int | None = None,
        deposit_percent: int | None = None,
        description: str | None = None,
        rules: list[tuple[int, int]] | None = None,  # [(hours_before, refund_percent)]
    ) -> Service:
        service = Service(
            master_id=master_id,
            name=name,
            duration_minutes=duration_minutes,
            price=price,
            deposit_amount=deposit_amount,
            deposit_percent=deposit_percent,
            description=description,
        )
        self.session.add(service)
        await self.session.flush()

        if rules:
            for hours_before, refund_percent in rules:
                rule = CancellationRule(
                    service_id=service.id,
                    hours_before=hours_before,
                    refund_percent=refund_percent,
                )
                self.session.add(rule)
            await self.session.flush()

        return service
