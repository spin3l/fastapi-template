"""Column mixins and helpers every module's `orm.py` builds on."""

import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Table, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.infrastructure.persistence.db import Base


def utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


class IdMixin:
    id: Mapped[int] = mapped_column(
        primary_key=True,
    )


class CreatedAtMixin:
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
    )


class TimestampsMixin(CreatedAtMixin):
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
    )


def association_table(name: str, left: str, right: str) -> Table:
    """A many-to-many table between two tables' ids, e.g. `order_tags(order_id, tag_id)`.

    Column names are the table names without their trailing "s", plus `_id`.
    """
    left_column, right_column = f"{left.removesuffix('s')}_id", f"{right.removesuffix('s')}_id"
    return Table(
        name,
        Base.metadata,
        Column(left_column, ForeignKey(f"{left}.id", ondelete="CASCADE"), primary_key=True),
        Column(right_column, ForeignKey(f"{right}.id", ondelete="CASCADE"), primary_key=True),
    )


async def load_by_ids[M: IdMixin](session: AsyncSession, model: type[M], ids: list[int]) -> list[M]:
    """The rows of `model` with these ids, e.g. to assign a relationship's list."""
    if not ids:
        return []
    return list(await session.scalars(select(model).where(model.id.in_(ids))))
