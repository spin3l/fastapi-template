import collections.abc
import typing

from app.groups.domain.group import UserProfile


class UserDirectory(typing.Protocol):
    """Registered users, owned by another module; groups only point at them by id."""

    async def find_by_email(self, email: str) -> UserProfile | None: ...

    async def get_many(self, user_ids: collections.abc.Collection[int]) -> dict[int, UserProfile]:
        """By id; ids without a user are left out."""
        ...
