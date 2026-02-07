from __future__ import annotations
from typing import Optional

from sqlalchemy import BigInteger, Boolean, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.bot.db.base import Base


class User(Base):
    __tablename__ = "users"

    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False, index=True)
    username: Mapped[Optional[str]] = mapped_column(String(255))
    first_name: Mapped[str] = mapped_column(String(255), nullable=False)
    last_name: Mapped[Optional[str]] = mapped_column(String(255))
    language_code: Mapped[str] = mapped_column(String(10), default="uz")
    role: Mapped[str] = mapped_column(String(20), default="client")
    is_blocked: Mapped[bool] = mapped_column(Boolean, default=False)

    master: Mapped[Optional["Master"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="user", uselist=False, lazy="selectin"
    )
