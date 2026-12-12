import collections.abc
import typing

from dependency_injector.wiring import Provide, inject
from fastapi import Depends, Request
{% if cookiecutter.__password %}
from fastapi.security import OAuth2PasswordBearer
{% else %}
from fastapi.security import OAuth2AuthorizationCodeBearer
{% endif %}

from app.auth.application.authorization_service import AuthorizationService
from app.auth.application.service import AuthService
from app.auth.domain.user import User
from app.auth.infrastructure.di import AuthContainer
from app.shared.config import Settings
from app.shared.infrastructure.di import SharedContainer

# `Authorization: Bearer <access token>`; the URLs only tell `/docs` how to get one.
{% if cookiecutter.__password %}
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")
# For public routes that show more to signed-in users: no token is no error.
optional_oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)
{% else %}
oauth2_scheme = OAuth2AuthorizationCodeBearer(
    authorizationUrl="/auth/google/login",
    tokenUrl="/auth/google/callback",
)
# For public routes that show more to signed-in users: no token is no error.
optional_oauth2_scheme = OAuth2AuthorizationCodeBearer(
    authorizationUrl="/auth/google/login",
    tokenUrl="/auth/google/callback",
    auto_error=False,
)
{% endif %}

AuthServiceDep = typing.Annotated[AuthService, Depends(Provide[AuthContainer.auth_service])]
SettingsDep = typing.Annotated[Settings, Depends(Provide[SharedContainer.settings])]
AuthorizationServiceDep = typing.Annotated[
    AuthorizationService,
    Depends(Provide[AuthContainer.authorization_service]),
]


@inject
async def get_current_user(
    token: typing.Annotated[str, Depends(oauth2_scheme)],
    auth_service: AuthServiceDep,
) -> User:
    return await auth_service.authenticate(token)


CurrentUserDep = typing.Annotated[User, Depends(get_current_user)]


@inject
async def get_optional_user(
    token: typing.Annotated[str | None, Depends(optional_oauth2_scheme)],
    auth_service: AuthServiceDep,
) -> User | None:
    """The signed-in user, or None without a token. A bad token is still a 401, so the client
    refreshes it instead of silently seeing less."""
    return None if token is None else await auth_service.authenticate(token)


OptionalUserDep = typing.Annotated[User | None, Depends(get_optional_user)]


@inject
async def get_authorization_service(
    authorization_service: AuthorizationServiceDep,
) -> AuthorizationService:
    return authorization_service


async def get_admin_user(user: CurrentUserDep) -> User:
    user.ensure_admin()
    return user


AdminUserDep = typing.Annotated[User, Depends(get_admin_user)]


def require_resource_access(
    resource_type: str,
    path_param: str,
) -> collections.abc.Callable[..., typing.Awaitable[User]]:
    """Admins pass; user admins pass only with a grant for the resource named in `path_param`.

    `@router.put("/{name}", dependencies=[Depends(require_resource_access("book", "name"))])`
    """

    async def dependency(
        request: Request,
        user: CurrentUserDep,
        authorization: typing.Annotated[
            AuthorizationService,
            Depends(get_authorization_service),
        ],
    ) -> User:
        resource_id = str(request.path_params[path_param])
        await authorization.ensure_can_manage(user, resource_type, resource_id)
        return user

    return dependency
