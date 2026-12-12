"""Cursor (keyset) pagination.

A list is sorted by a key, a tuple of column values that ends with the row's id, so every row's key
is unique. A cursor points between two rows: it holds the key of the row it was built from, and
whether it reads forward (rows after it) or backward (rows before it). Unlike an offset, a cursor
stays on the same rows when rows are added or deleted before it, and the database finds its page
through the sort index instead of skipping rows.
"""

import collections.abc
import dataclasses
import typing

from app.shared.domain.exceptions import DomainError

Key = tuple[typing.Any, ...]


class InvalidCursorError(DomainError):
    message = "The cursor is not valid for this list"


@dataclasses.dataclass(frozen=True, slots=True)
class Cursor:
    key: Key
    backward: bool = False


@dataclasses.dataclass(frozen=True, slots=True)
class PageRequest:
    """`limit` rows after (or, for a backward cursor, before) `cursor`; no cursor: the first."""

    limit: int
    cursor: Cursor | None = None


@dataclasses.dataclass(frozen=True, slots=True)
class Page[T]:
    """One page in list order, the cursors to its neighbours (None: there is none) and how many
    rows the whole list has."""

    items: list[T]
    total: int
    next: Cursor | None = None
    prev: Cursor | None = None

    def map[U](self, convert: collections.abc.Callable[[T], U]) -> "Page[U]":
        return Page([convert(item) for item in self.items], self.total, self.next, self.prev)


# Fetches up to `limit` rows strictly after `cursor.key` in list order (backward cursor: strictly
# before it, nearest first); no cursor: from the start of the list.
type Fetch[T] = collections.abc.Callable[[Cursor | None, int], collections.abc.Awaitable[list[T]]]


async def paginate[T](
    fetch: Fetch[T],
    request: PageRequest,
    key_of: collections.abc.Callable[[T], Key],
    total: int,
) -> Page[T]:
    """Builds the page for `request` from `fetch`, asking it for one extra row to learn whether
    there are more."""
    cursor = request.cursor
    if cursor is not None and cursor.backward:
        rows = await fetch(cursor, request.limit + 1)
        if len(rows) <= request.limit:
            # Back at the start: a full first page instead of a short one.
            return await paginate(fetch, PageRequest(request.limit), key_of, total)
        items = rows[: request.limit][::-1]
        return Page(
            items,
            total,
            next=Cursor(key_of(items[-1])),
            prev=Cursor(key_of(items[0]), backward=True),
        )

    rows = await fetch(cursor, request.limit + 1)
    items = rows[: request.limit]
    has_next = len(rows) > request.limit
    prev = None
    if cursor is not None:
        # Rows before this page; an empty page (its rows deleted) reads back from its cursor.
        prev = Cursor(key_of(items[0]) if items else cursor.key, backward=True)
    return Page(
        items,
        total,
        next=Cursor(key_of(items[-1])) if has_next else None,
        prev=prev,
    )


async def paginate_list[T](
    rows: list[T],
    request: PageRequest,
    key_of: collections.abc.Callable[[T], Key],
) -> Page[T]:
    """`paginate` over rows already in memory, sorted by `key_of`."""

    async def fetch(cursor: Cursor | None, limit: int) -> list[T]:
        if cursor is None:
            return rows[:limit]
        if cursor.backward:
            return [r for r in reversed(rows) if key_of(r) < cursor.key][:limit]
        return [r for r in rows if key_of(r) > cursor.key][:limit]

    return await paginate(fetch, request, key_of, len(rows))
