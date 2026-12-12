import typing

from app.groups.application.ports import GroupScopedRepository
from app.shared.application.ports import UnitOfWork

# Sorted separately so the import order doesn't depend on the module name.
# isort: split
from app.{{ cookiecutter.module_name }}.domain import {{ cookiecutter.__entity_class }}


class {{ cookiecutter.__module_class }}UnitOfWork(UnitOfWork, typing.Protocol):
    {{ cookiecutter.module_name }}: GroupScopedRepository[{{ cookiecutter.__entity_class }}]
