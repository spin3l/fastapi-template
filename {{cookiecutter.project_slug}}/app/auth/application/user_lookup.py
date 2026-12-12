import collections.abc
import dataclasses

from app.auth.application.ports.unit_of_work import AuthUnitOfWork
from app.auth.domain.user import User, normalize_email


@dataclasses.dataclass(frozen=True, slots=True)
class UserLookup:
    """Read-only access to registered users, for other modules (e.g. a team's members)."""

    uow: collections.abc.Callable[[], AuthUnitOfWork]

    async def find_by_email(self, email: str) -> User | None:
        async with self.uow() as uow:
            return await uow.users.get_by_email(normalize_email(email))

    async def get_many(self, user_ids: collections.abc.Collection[int]) -> list[User]:
        async with self.uow() as uow:
            return await uow.users.get_many(user_ids)
