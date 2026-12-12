from fastapi import APIRouter, Depends

from app.features.domain.constants import Features
from app.features.infrastructure.http.dependencies import require_feature
from app.groups.infrastructure.scoped.router import EntityMeta, group_scoped_router

# Sorted separately so the import order doesn't depend on the module name.
# isort: split
from app.{{ cookiecutter.module_name }}.domain import permissions
from app.{{ cookiecutter.module_name }}.domain.{{ cookiecutter.entity_name }} import {{ cookiecutter.__entity_class }}
from app.{{ cookiecutter.module_name }}.infrastructure.http.dependencies import get_{{ cookiecutter.entity_name }}_service
from app.{{ cookiecutter.module_name }}.infrastructure.http.schemas import (
    {{ cookiecutter.__entity_class }}Response,
    {{ cookiecutter.__entity_class }}Write,
)


def _{{ cookiecutter.entity_name }}(
    body: {{ cookiecutter.__entity_class }}Write,
    meta: EntityMeta,
) -> {{ cookiecutter.__entity_class }}:
    return {{ cookiecutter.__entity_class }}(
        name=body.name,
        value=body.value,
        **meta,
    )


# Hidden (404) unless the feature flag is on, before any other check.
router = APIRouter(
    dependencies=[Depends(require_feature(Features.{{ cookiecutter.module_name.upper() }}))],
)

# `GET/POST /groups/{group_id}/<module>/`, `GET .../page`, `POST .../bulk-delete` and
# `GET/PUT/DELETE .../{entity_id}`. Members read; writing needs `Permission.WRITE`.
router.include_router(
    group_scoped_router(
        path="{{ cookiecutter.module_name }}",
        kind="{{ cookiecutter.entity_name }}",
        service=get_{{ cookiecutter.entity_name }}_service,
        write_permission=permissions.Permission.WRITE,
        write_schema={{ cookiecutter.__entity_class }}Write,
        response_schema={{ cookiecutter.__entity_class }}Response,
        to_entity=_{{ cookiecutter.entity_name }},
    ),
)
