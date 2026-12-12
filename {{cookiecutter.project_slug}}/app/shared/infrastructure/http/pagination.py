"""Cursor pagination over HTTP: `?limit=&cursor=` in, `{data, pagination}` out.

Cursors are opaque to clients: URL-safe base64 of `{"k": [key values], "b": backward}`.
"""

import base64
import binascii
import json
import typing

import pydantic
from fastapi import Depends, Query

from app.shared.domain.pagination import Cursor, InvalidCursorError, Page, PageRequest
from app.shared.infrastructure.http.schemas import BaseSchema

DEFAULT_LIMIT = 25
MAX_LIMIT = 100


def encode_cursor(cursor: Cursor) -> str:
    raw = json.dumps({"k": list(cursor.key), "b": cursor.backward}, separators=(",", ":"))
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def decode_cursor(token: str) -> Cursor:
    try:
        raw = json.loads(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)))
        key, backward = raw["k"], raw["b"]
    except (binascii.Error, ValueError, TypeError, KeyError):
        raise InvalidCursorError() from None
    if not isinstance(key, list) or not key or not isinstance(backward, bool):
        raise InvalidCursorError()
    return Cursor(key=tuple(key), backward=backward)


def _page_request(
    limit: typing.Annotated[int, Query(ge=1, le=MAX_LIMIT, description="Rows per page")] = (
        DEFAULT_LIMIT
    ),
    cursor: typing.Annotated[
        str | None,
        Query(description="`nextCursor` or `prevCursor` of a page; leave out for the first"),
    ] = None,
) -> PageRequest:
    return PageRequest(limit=limit, cursor=None if cursor is None else decode_cursor(cursor))


PageRequestDep = typing.Annotated[PageRequest, Depends(_page_request)]


class PaginationInfo(BaseSchema):
    next_cursor: str | None
    prev_cursor: str | None
    # Whether there are rows after this page (`next_cursor` is set).
    has_more: bool
    limit: int
    # Rows in the whole list.
    total: int


class CursorPage[T: pydantic.BaseModel](BaseSchema):
    data: list[T]
    pagination: PaginationInfo

    @classmethod
    def of(cls, page: Page[T], request: PageRequest) -> typing.Self:
        return cls(
            data=page.items,
            pagination=PaginationInfo(
                next_cursor=None if page.next is None else encode_cursor(page.next),
                prev_cursor=None if page.prev is None else encode_cursor(page.prev),
                has_more=page.next is not None,
                limit=request.limit,
                total=page.total,
            ),
        )
