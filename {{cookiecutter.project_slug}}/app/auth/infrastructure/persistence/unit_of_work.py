import dataclasses
import typing

from sqlalchemy.ext.asyncio import AsyncSession

{% if cookiecutter.__password %}
from app.auth.application.ports.attempt_repository import AttemptRepository
{% endif %}
from app.auth.application.ports.resource_grant_repository import ResourceGrantRepository
from app.auth.application.ports.unit_of_work import AuthUnitOfWork
from app.auth.application.ports.user_repository import UserRepository
{% if cookiecutter.__password %}
from app.auth.infrastructure.persistence.sqlalchemy_attempt_repository import (
    SqlAlchemyAttemptRepository,
)
{% endif %}
from app.auth.infrastructure.persistence.sqlalchemy_grant_repository import (
    SqlAlchemyResourceGrantRepository,
)
from app.auth.infrastructure.persistence.sqlalchemy_repository import SqlAlchemyUserRepository
from app.shared.infrastructure.persistence.unit_of_work import SqlAlchemyUnitOfWork


@dataclasses.dataclass(slots=True)
class SqlAlchemyAuthUnitOfWork(SqlAlchemyUnitOfWork, AuthUnitOfWork):
    users: UserRepository = dataclasses.field(init=False)
    grants: ResourceGrantRepository = dataclasses.field(init=False)
{% if cookiecutter.__password %}
    attempts: AttemptRepository = dataclasses.field(init=False)
{% endif %}

    @typing.override
    def _bind(self, session: AsyncSession) -> None:
        self.users = SqlAlchemyUserRepository(session=session)
        self.grants = SqlAlchemyResourceGrantRepository(session=session)
{% if cookiecutter.__password %}
        self.attempts = SqlAlchemyAttemptRepository(session=session)
{% endif %}
