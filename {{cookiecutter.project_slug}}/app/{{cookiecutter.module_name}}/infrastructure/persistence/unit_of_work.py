import dataclasses
import typing

from sqlalchemy.ext.asyncio import AsyncSession

from app.groups.application.ports.group_scoped_repository import GroupScopedRepository
from app.shared.infrastructure.persistence.unit_of_work import SqlAlchemyUnitOfWork

# Sorted separately so the import order doesn't depend on the module name.
# isort: split
from app.{{ cookiecutter.module_name }}.application.ports.unit_of_work import {{ cookiecutter.__module_class }}UnitOfWork
from app.{{ cookiecutter.module_name }}.domain.{{ cookiecutter.entity_name }} import {{ cookiecutter.__entity_class }}
from app.{{ cookiecutter.module_name }}.infrastructure.persistence.sqlalchemy_repository import (
    SqlAlchemy{{ cookiecutter.__entity_class }}Repository,
)


@dataclasses.dataclass(slots=True)
class SqlAlchemy{{ cookiecutter.__module_class }}UnitOfWork(
    SqlAlchemyUnitOfWork,
    {{ cookiecutter.__module_class }}UnitOfWork,
):
    {{ cookiecutter.module_name }}: GroupScopedRepository[{{ cookiecutter.__entity_class }}] = dataclasses.field(
        init=False,
    )

    @typing.override
    def _bind(self, session: AsyncSession) -> None:
        self.{{ cookiecutter.module_name }} = SqlAlchemy{{ cookiecutter.__entity_class }}Repository(
            session=session,
        )
