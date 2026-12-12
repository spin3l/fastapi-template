"""Composition root: plugs every module's container into one, and its ports into each other.

Each module picks its own adapters in `app/<module>/infrastructure/di.py`; this container only
connects them (e.g. groups' users come from auth) and wires them into the HTTP adapters.
"""

import types

from dependency_injector import containers, providers

import app.tables  # noqa: F401  (every table in `Base.metadata`, so foreign keys resolve)
from app.auth.infrastructure.di import AuthContainer
from app.features.infrastructure.di import FeaturesContainer
from app.groups.infrastructure.di import GroupsContainer
from app.shared.infrastructure.di import SharedContainer

# Sorted separately so the import order doesn't depend on the module name.
# isort: split
from app.{{ cookiecutter.module_name }}.domain import permissions as {{ cookiecutter.module_name }}_permissions
from app.{{ cookiecutter.module_name }}.infrastructure.di import {{ cookiecutter.__module_class }}Container

# What a group's members may be given; each module that checks permissions defines its own.
KNOWN_PERMISSIONS = frozenset({{ cookiecutter.module_name }}_permissions.Permission)


class Container(containers.DeclarativeContainer):
    shared = providers.Container(SharedContainer)

    auth = providers.Container(AuthContainer, shared=shared)

    features = providers.Container(FeaturesContainer, shared=shared)

    groups = providers.Container(
        GroupsContainer,
        shared=shared,
        auth=auth,
        known_permissions=providers.Object(KNOWN_PERMISSIONS),
    )

    {{ cookiecutter.module_name }} = providers.Container(
        {{ cookiecutter.__module_class }}Container,
        shared=shared,
    )


def wire(container: Container, modules: list[types.ModuleType]) -> None:
    """Each module's `Provide[...]` names its own container (or one below it), so every
    sub-container is wired into every module."""
    for module_container in (
        container.shared,
        container.auth,
        container.features,
        container.groups,
        container.{{ cookiecutter.module_name }},
    ):
        module_container().wire(modules=modules)
