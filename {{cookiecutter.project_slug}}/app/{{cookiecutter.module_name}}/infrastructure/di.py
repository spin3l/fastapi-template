"""The {{ cookiecutter.module_name }} module's providers."""

import operator

from dependency_injector import containers, providers

from app.groups.application.scoped import GroupScopedService
from app.shared.infrastructure.di import unit_of_work

# Sorted separately so the import order doesn't depend on the module name.
# isort: split
from app.{{ cookiecutter.module_name }}.infrastructure.persistence.unit_of_work import (
    SqlAlchemy{{ cookiecutter.__module_class }}UnitOfWork,
)


class {{ cookiecutter.__module_class }}Container(containers.DeclarativeContainer):
    shared = providers.DependenciesContainer()

    # A zero-arg callable that opens the module's unit of work, one per use case.
    {{ cookiecutter.module_name }}_uow = unit_of_work(
        SqlAlchemy{{ cookiecutter.__module_class }}UnitOfWork,
        shared.session_factory,
    )

    # The generic group-scoped CRUD over the unit of work's repository. Use cases with rules
    # of their own go in a service in `application/` (next to, or subclassing, it).
    {{ cookiecutter.entity_name }}_service = providers.Factory(
        GroupScopedService,
        kind="{{ cookiecutter.__entity_label }}",
        uow={{ cookiecutter.module_name }}_uow,
        repository=operator.attrgetter("{{ cookiecutter.module_name }}"),
    )
