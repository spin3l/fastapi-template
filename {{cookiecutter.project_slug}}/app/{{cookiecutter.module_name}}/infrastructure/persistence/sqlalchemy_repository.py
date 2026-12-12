import dataclasses

from app.groups.infrastructure.scoped.repository import SqlAlchemyGroupScopedRepository

# Sorted separately so the import order doesn't depend on the module name.
# isort: split
from app.{{ cookiecutter.module_name }}.domain import exceptions
from app.{{ cookiecutter.module_name }}.domain.{{ cookiecutter.entity_name }} import {{ cookiecutter.__entity_class }}
from app.{{ cookiecutter.module_name }}.infrastructure.persistence.orm import {{ cookiecutter.__entity_class }}Model


@dataclasses.dataclass(frozen=True, slots=True)
class SqlAlchemy{{ cookiecutter.__entity_class }}Repository(
    SqlAlchemyGroupScopedRepository[{{ cookiecutter.__entity_class }}, {{ cookiecutter.__entity_class }}Model],
):
    """Every group-scoped read and write comes from the generic base (built on
    `GenericRepository`); this only names the model and what a broken unique constraint means.

    Runs inside a unit of work's session: it flushes but never commits.
    """

    model: type[{{ cookiecutter.__entity_class }}Model] = {{ cookiecutter.__entity_class }}Model
    integrity_error = exceptions.{{ cookiecutter.__entity_class }}NameTakenError
