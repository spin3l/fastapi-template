import dataclasses
import typing

from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.application.ports import (
{% if cookiecutter.__password %}
    AttemptRepository,
{% endif %}
    AuthUnitOfWork,
    ResourceGrantRepository,
    UserRepository,
)
from app.shared.infrastructure.persistence import SqlAlchemyUnitOfWork

{% if cookiecutter.__password %}
from .sqlalchemy_attempt_repository import (
    SqlAlchemyAttemptRepository,
)
{% endif %}
from .sqlalchemy_grant_repository import (
    SqlAlchemyResourceGrantRepository,
)
from .sqlalchemy_repository import SqlAlchemyUserRepository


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
