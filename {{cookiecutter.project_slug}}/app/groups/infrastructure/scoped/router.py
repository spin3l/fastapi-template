"""Builds the five standard routes for one group-shared model."""

import collections.abc
import dataclasses
import typing

from fastapi import APIRouter, Depends, status

from app.auth.infrastructure.http.dependencies import CurrentUserDep
from app.groups.application.scoped import GroupScopedService
from app.groups.domain.group_owned import GroupOwned
from app.groups.infrastructure.http.dependencies import require_group_access
from app.groups.infrastructure.http.schemas import BulkDeleteRequest, DeletedResponse
from app.shared.infrastructure.http.pagination import CursorPage, PageRequestDep
from app.shared.infrastructure.http.schemas import BaseSchema

Service = GroupScopedService[typing.Any, typing.Any]


class EntityMeta(typing.TypedDict):
    """The `GroupOwned` fields a route knows; `to_entity` adds the body's fields."""

    group_id: int
    id: int | None
    created_by: int | None


def group_scoped_router[E: GroupOwned](
    *,
    path: str,
    kind: str,
    service: collections.abc.Callable[..., typing.Awaitable[Service]],
    # Defined by the module that owns the model, e.g. "orders.write".
    write_permission: str,
    write_schema: type[BaseSchema],
    response_schema: type[BaseSchema],
    to_entity: collections.abc.Callable[[typing.Any, EntityMeta], E],
    list_routes: collections.abc.Callable[[APIRouter], None] | None = None,
) -> APIRouter:
    """`GET/POST /groups/{group_id}/<path>/`, `GET .../page` (cursor pages),
    `POST .../bulk-delete` and `GET/PUT/DELETE .../{entity_id}`.

    Members read; writes need `write_permission` (admins and group admins always pass).
    Pass `list_routes` to define custom `GET /` and `GET /page` routes (e.g. with filters); it
    runs before `/{entity_id}` is defined, which would otherwise catch `/page`.
    """
    router = APIRouter(
        prefix="/groups/{group_id}/" + path,
        tags=[kind.replace("_", " ").title()],
    )
    read = [Depends(require_group_access())]
    write = [Depends(require_group_access(write_permission))]
    label = kind.replace("_", " ")

    def respond(entity: E) -> BaseSchema:
        return response_schema.model_validate(dataclasses.asdict(entity))

    if list_routes is not None:
        list_routes(router)
    else:

        @router.get(
            "/page",
            response_model=CursorPage[response_schema],  # type: ignore[valid-type]
            dependencies=read,
            name=f"page_{kind}s",
            summary=f"One page of {label}s",
        )
        async def page_entities(
            group_id: int,
            page: PageRequestDep,
            crud: typing.Annotated[Service, Depends(service)],
        ) -> CursorPage[BaseSchema]:
            found = await crud.list_page(group_id, page)
            return CursorPage[BaseSchema].of(found.map(respond), page)

        @router.get(
            "/",
            response_model=list[response_schema],  # type: ignore[valid-type]
            dependencies=read,
            name=f"list_{kind}s",
            summary=f"List {label}s",
        )
        async def list_entities(
            group_id: int,
            crud: typing.Annotated[Service, Depends(service)],
        ) -> list[BaseSchema]:
            return [respond(entity) for entity in await crud.list_all(group_id)]

    @router.post(
        "/",
        response_model=response_schema,
        status_code=status.HTTP_201_CREATED,
        dependencies=write,
        name=f"create_{kind}",
        summary=f"Create a {label}",
    )
    async def create_entity(
        group_id: int,
        body: write_schema,  # type: ignore[valid-type]
        actor: CurrentUserDep,
        crud: typing.Annotated[Service, Depends(service)],
    ) -> BaseSchema:
        meta = EntityMeta(group_id=group_id, id=None, created_by=actor.id)
        return respond(await crud.create(to_entity(body, meta)))

    # Before "/{entity_id}", which would otherwise catch "/bulk-delete".
    @router.post(
        "/bulk-delete",
        response_model=DeletedResponse,
        dependencies=write,
        name=f"bulk_delete_{kind}s",
        summary=f"Delete several {label}s at once (all or none)",
    )
    async def bulk_delete_entities(
        group_id: int,
        body: BulkDeleteRequest,
        crud: typing.Annotated[Service, Depends(service)],
    ) -> DeletedResponse:
        return DeletedResponse(deleted=await crud.delete_many(group_id, body.ids))

    @router.get(
        "/{entity_id}",
        response_model=response_schema,
        dependencies=read,
        name=f"get_{kind}",
        summary=f"Get a {label}",
    )
    async def get_entity(
        group_id: int,
        entity_id: int,
        crud: typing.Annotated[Service, Depends(service)],
    ) -> BaseSchema:
        return respond(await crud.get(group_id, entity_id))

    @router.put(
        "/{entity_id}",
        response_model=response_schema,
        dependencies=write,
        name=f"update_{kind}",
        summary=f"Replace a {label}",
    )
    async def update_entity(
        group_id: int,
        entity_id: int,
        body: write_schema,  # type: ignore[valid-type]
        crud: typing.Annotated[Service, Depends(service)],
    ) -> BaseSchema:
        meta = EntityMeta(group_id=group_id, id=entity_id, created_by=None)
        return respond(await crud.update(to_entity(body, meta)))

    @router.delete(
        "/{entity_id}",
        status_code=status.HTTP_204_NO_CONTENT,
        dependencies=write,
        name=f"delete_{kind}",
        summary=f"Delete a {label}",
    )
    async def delete_entity(
        group_id: int,
        entity_id: int,
        crud: typing.Annotated[Service, Depends(service)],
    ) -> None:
        await crud.delete(group_id, entity_id)

    return router
