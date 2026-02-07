from __future__ import annotations
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.db.models.master import Master
from src.bot.db.repositories.base import BaseRepository


class MasterRepository(BaseRepository[Master]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, Master)

    async def get_by_user_id(self, user_id: int) -> Master | None:
        result = await self.session.execute(
            select(Master).where(Master.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def get_by_slug(self, slug: str) -> Master | None:
        result = await self.session.execute(
            select(Master).where(Master.slug == slug)
        )
        return result.scalar_one_or_none()

    async def slug_exists(self, slug: str) -> bool:
        result = await self.session.execute(
            select(Master.id).where(Master.slug == slug)
        )
        return result.scalar_one_or_none() is not None

    async def create_master(
        self,
        user_id: int,
        display_name: str,
        slug: str,
        description: str | None = None,
        avatar_file_id: str | None = None,
    ) -> Master:
        return await self.create(
            user_id=user_id,
            display_name=display_name,
            slug=slug,
            description=description,
            avatar_file_id=avatar_file_id,
            is_onboarded=True,
        )
