import asyncio

import pytest

from app.shared.domain.pagination import Cursor, PageRequest, paginate_list
from app.shared.infrastructure.http.pagination import decode_cursor, encode_cursor

ROWS = list(range(1, 8))


def _key(row: int) -> tuple[int]:
    return (row,)


def test_walks_forward_then_back() -> None:
    first = asyncio.run(paginate_list(ROWS, PageRequest(3), _key))
    assert (first.items, first.prev, first.total) == ([1, 2, 3], None, 7)
    assert first.next is not None
    second = asyncio.run(paginate_list(ROWS, PageRequest(3, first.next), _key))
    assert second.items == [4, 5, 6]
    assert second.next is not None
    last = asyncio.run(paginate_list(ROWS, PageRequest(3, second.next), _key))
    assert (last.items, last.next) == ([7], None)

    assert last.prev is not None
    assert (asyncio.run(paginate_list(ROWS, PageRequest(3, last.prev), _key))).items == [4, 5, 6]


def test_backward_near_the_start_returns_a_full_first_page() -> None:
    page = asyncio.run(paginate_list(ROWS, PageRequest(3, Cursor((3,), backward=True)), _key))
    assert (page.items, page.prev) == ([1, 2, 3], None)


def test_an_emptied_page_points_back() -> None:
    # Every row after the cursor was deleted.
    page = asyncio.run(paginate_list(ROWS, PageRequest(3, Cursor((7,))), _key))
    assert page.items == []
    assert page.prev == Cursor((7,), backward=True)


@pytest.mark.parametrize("cursor", [Cursor((1, "a")), Cursor((5,), backward=True)])
def test_cursors_round_trip(cursor: Cursor) -> None:
    assert decode_cursor(encode_cursor(cursor)) == cursor
