import collections.abc
import typing

from app.auth.domain.user import User


class UserRepository(typing.Protocol):
    async def get_by_id(self, user_id: int) -> User | None: ...

    async def get_by_email(self, email: str) -> User | None: ...

    async def get_many(self, user_ids: collections.abc.Collection[int]) -> list[User]:
        """The users with these ids that exist, sorted by id."""
        ...
{% if cookiecutter.__google %}

    async def get_by_google_subject(self, subject: str) -> User | None: ...
{% endif %}

    async def add(self, user: User) -> User: ...

    async def update(self, user: User) -> User: ...
