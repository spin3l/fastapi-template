import typing

from dependency_injector.wiring import Provide, inject
from fastapi import Depends

from app.groups.application.scoped import GroupScopedService

# Sorted separately so the import order doesn't depend on the module name.
# isort: split
from app.{{ cookiecutter.module_name }}.infrastructure.di import {{ cookiecutter.__module_class }}Container

# `group_scoped_router` builds its routes in a function, which `container.wire` can't patch,
# so the service comes through a module-level getter.
ScopedService = GroupScopedService[typing.Any, typing.Any]


@inject
async def get_{{ cookiecutter.entity_name }}_service(
    service: typing.Annotated[
        ScopedService,
        Depends(Provide[{{ cookiecutter.__module_class }}Container.{{ cookiecutter.entity_name }}_service]),
    ],
) -> ScopedService:
    return service
