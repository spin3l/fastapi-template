"""Cursor pages straight from the database: `WHERE (sort columns) > (cursor key)`, so a page is
found through the sort index, however deep it is."""

import collections.abc
import typing

from sqlalchemy import Select, func, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.shared.domain.pagination import Cursor, InvalidCursorError, Page, PageRequest, paginate

SortColumns = collections.abc.Sequence[InstrumentedAttribute[typing.Any]]


async def keyset_page[M](
    session: AsyncSession,
    query: Select[tuple[M]],
    order: SortColumns,
    request: PageRequest,
) -> Page[M]:
    """One page of `query`'s rows sorted by `order`, which must end with a unique column."""

    def key_of(model: M) -> tuple[typing.Any, ...]:
        return tuple(getattr(model, column.key) for column in order)

    async def fetch(cursor: Cursor | None, limit: int) -> list[M]:
        page = query
        backward = cursor is not None and cursor.backward
        if cursor is not None:
            _check(cursor, order)
            row, key = tuple_(*order), tuple_(*cursor.key)
            page = page.where(row < key if backward else row > key)
        page = page.order_by(*(c.desc() if backward else c.asc() for c in order)).limit(limit)
        return list(await session.scalars(page))

    total = await session.scalar(select(func.count()).select_from(query.subquery()))
    return await paginate(fetch, request, key_of, total or 0)


def _check(cursor: Cursor, order: SortColumns) -> None:
    """A key with a value of the right type per sort column; anything else is not our cursor."""
    if len(cursor.key) != len(order):
        raise InvalidCursorError()
    for value, column in zip(cursor.key, order, strict=True):
        expected = column.expression.type.python_type
        if not isinstance(value, expected) or isinstance(value, bool) is not (expected is bool):
            raise InvalidCursorError()
