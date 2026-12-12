"""Sessions, whichever way the user signed in: refresh, logout and who's signed in.

The sign-in routes live beside this file, one per method; they answer with `token_response`.
"""

import typing

from dependency_injector.wiring import inject
from fastapi import APIRouter, Cookie, Request, Response, status

from app.auth.application.service import TokenPair
from app.auth.domain.exceptions import InvalidTokenError
from app.auth.infrastructure.http.dependencies import AuthServiceDep, CurrentUserDep, SettingsDep
from app.auth.infrastructure.http.schemas import TokenResponse, UserResponse
from app.shared.config import Settings

REFRESH_COOKIE = "refresh_token"

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


@router.post("/refresh", response_model=TokenResponse)
@inject
async def refresh(
    request: Request,
    response: Response,
    auth_service: AuthServiceDep,
    settings: SettingsDep,
    refresh_token: typing.Annotated[str | None, Cookie(alias=REFRESH_COOKIE)] = None,
) -> TokenResponse:
    """A new access token (and refresh cookie) for the refresh cookie set at sign-in."""
    if refresh_token is None:
        raise InvalidTokenError()
    tokens = await auth_service.refresh(refresh_token)
    return token_response(request, response, settings, tokens)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
@inject
async def logout(
    response: Response,
    auth_service: AuthServiceDep,
    refresh_token: typing.Annotated[str | None, Cookie(alias=REFRESH_COOKIE)] = None,
) -> None:
    """Signs out everywhere: every token issued to the user stops working, not just this
    browser's cookie."""
    await auth_service.logout(refresh_token)
    response.delete_cookie(REFRESH_COOKIE, httponly=True, samesite="strict")


@router.get("/me", response_model=UserResponse)
async def me(user: CurrentUserDep) -> UserResponse:
    return UserResponse.model_validate(user, from_attributes=True)


def token_response(
    request: Request,
    response: Response,
    settings: Settings,
    tokens: TokenPair,
) -> TokenResponse:
    """The access token in the body; the refresh token in a cookie scripts can't read."""
    response.set_cookie(
        REFRESH_COOKIE,
        tokens.refresh,
        max_age=settings.jwt_refresh_token_ttl_minutes * 60,
        httponly=True,
        samesite="strict",
        secure=request.url.scheme == "https",
    )
    return TokenResponse(access_token=tokens.access)
