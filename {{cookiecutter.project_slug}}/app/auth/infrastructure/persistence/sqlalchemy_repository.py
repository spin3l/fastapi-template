import collections.abc
import dataclasses
import typing

from app.auth.application.ports.user_repository import UserRepository
from app.auth.domain.exceptions import EmailAlreadyRegisteredError
from app.auth.domain.user import User
from app.auth.infrastructure.persistence.orm import UserModel
from app.shared.infrastructure.persistence.repository import CreateMixin


@dataclasses.dataclass(frozen=True, slots=True)
class SqlAlchemyUserRepository(CreateMixin[User, UserModel], UserRepository):
    """Runs inside a `SqlAlchemyUnitOfWork` session; it flushes but never commits."""

    model: type[UserModel] = UserModel
    # The services check for duplicates first, but two concurrent requests can both pass that
    # check; the unique constraints are the real guarantee (a clash on any of them is a 409).
    integrity_error = EmailAlreadyRegisteredError

    @typing.override
    async def get_by_id(self, user_id: int) -> User | None:
        return await self.find(id=user_id)

    @typing.override
    async def get_by_email(self, email: str) -> User | None:
        return await self.find(email=email)

    @typing.override
    async def get_many(self, user_ids: collections.abc.Collection[int]) -> list[User]:
        if not user_ids:
            return []
        return await self.list_objects(UserModel.id.in_(user_ids))

{% if cookiecutter.__google %}
    @typing.override
    async def get_by_google_subject(self, subject: str) -> User | None:
        return await self.find(google_subject=subject)

{% endif %}
    @typing.override
    async def update(self, user: User) -> User:
        model = await self.session.merge(UserModel.from_domain(user))
        await self.flush()
        return model.to_domain()

    @typing.override
    async def build(self, entity: User) -> UserModel:
        return UserModel.from_domain(entity)
