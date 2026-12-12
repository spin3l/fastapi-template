import collections.abc
import typing

from dependency_injector.wiring import Provide, inject
from fastapi import Depends, Request

from app.auth.domain.user import User
from app.auth.infrastructure.http.dependencies import CurrentUserDep
from app.groups.application.access import GroupAccess
from app.groups.application.service import GroupService
from app.groups.infrastructure.di import GroupsContainer

GroupServiceDep = typing.Annotated[GroupService, Depends(Provide[GroupsContainer.group_service])]


@inject
async def get_group_access(
    access: typing.Annotated[GroupAccess, Depends(Provide[GroupsContainer.group_access])],
) -> GroupAccess:
    return access


def require_group_access(
    permission: str | None = None,
    path_param: str = "group_id",
) -> collections.abc.Callable[..., typing.Awaitable[User]]:
    """Guards anything a group owns, for the group named in `path_param`.

    Admins and the group's admins always pass. Members pass for reads (`permission=None`), and
    for writes only when they hold `permission` (set via `PUT .../members/{id}/permissions`).
    """

    async def dependency(
        request: Request,
        user: CurrentUserDep,
        access: typing.Annotated[GroupAccess, Depends(get_group_access)],
    ) -> User:
        await access.ensure(user, int(request.path_params[path_param]), permission)
        return user

    return dependency
