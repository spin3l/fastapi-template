import collections.abc
import dataclasses
import typing

from app.auth.application.user_lookup import UserLookup
from app.auth.domain.user import User
from app.groups.application.ports.user_directory import UserDirectory
from app.groups.domain.group import UserProfile


def _profile(user: User) -> UserProfile:
    assert user.id is not None
    return UserProfile(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        last_login_at=user.last_login_at,
    )


@dataclasses.dataclass(frozen=True, slots=True)
class AuthUserDirectory(UserDirectory):
    """Members are the auth module's users."""

    users: UserLookup

    @typing.override
    async def find_by_email(self, email: str) -> UserProfile | None:
        user = await self.users.find_by_email(email)
        return None if user is None else _profile(user)

    @typing.override
    async def get_many(self, user_ids: collections.abc.Collection[int]) -> dict[int, UserProfile]:
        return {p.id: p for p in map(_profile, await self.users.get_many(user_ids))}
