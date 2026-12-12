import dataclasses

from app.groups.infrastructure.scoped import SqlAlchemyGroupScopedRepository

# Sorted separately so the import order doesn't depend on the module name.
# isort: split
from app.{{ cookiecutter.module_name }}.domain import {{ cookiecutter.__entity_class }}, exceptions

from .orm import {{ cookiecutter.__entity_class }}Model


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
