import dataclasses
import typing

from tests.fakes.groups import InMemoryGroupScopedRepository
from tests.fakes.shared import InMemoryUnitOfWork

# Sorted separately so the import order doesn't depend on the module name.
# isort: split
from app.{{ cookiecutter.module_name }}.application.ports.unit_of_work import {{ cookiecutter.__module_class }}UnitOfWork
from app.{{ cookiecutter.module_name }}.domain import exceptions
from app.{{ cookiecutter.module_name }}.domain.{{ cookiecutter.entity_name }} import {{ cookiecutter.__entity_class }}


@dataclasses.dataclass
class InMemory{{ cookiecutter.__entity_class }}Repository(InMemoryGroupScopedRepository[{{ cookiecutter.__entity_class }}]):
    """Keeps names unique per group, as the table's constraint does."""

    @typing.override
    async def add(self, entity: {{ cookiecutter.__entity_class }}) -> {{ cookiecutter.__entity_class }}:
        self._ensure_name_free(entity)
        return await super().add(entity)

    @typing.override
    async def update(self, entity: {{ cookiecutter.__entity_class }}) -> {{ cookiecutter.__entity_class }}:
        self._ensure_name_free(entity)
        return await super().update(entity)

    def _ensure_name_free(self, entity: {{ cookiecutter.__entity_class }}) -> None:
        if any(
            row.group_id == entity.group_id and row.name == entity.name and row.id != entity.id
            for row in self.rows.values()
        ):
            raise exceptions.{{ cookiecutter.__entity_class }}NameTakenError()


@dataclasses.dataclass
class Fake{{ cookiecutter.__module_class }}UnitOfWork(InMemoryUnitOfWork, {{ cookiecutter.__module_class }}UnitOfWork):
    {{ cookiecutter.module_name }}: InMemory{{ cookiecutter.__entity_class }}Repository = dataclasses.field(
        default_factory=InMemory{{ cookiecutter.__entity_class }}Repository,
    )
