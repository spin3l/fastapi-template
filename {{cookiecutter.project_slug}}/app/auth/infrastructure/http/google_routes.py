import secrets
import typing

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Cookie, Depends, Request, Response
from fastapi.responses import RedirectResponse

from app.auth.application.google_login import GoogleLoginService
from app.auth.domain.exceptions import InvalidOAuthStateError
from app.auth.infrastructure.di import AuthContainer
from app.auth.infrastructure.http.dependencies import SettingsDep
from app.auth.infrastructure.http.routes import token_response
from app.auth.infrastructure.http.schemas import TokenResponse

GOOGLE_STATE_COOKIE = "google_oauth_state"

GoogleLoginDep = typing.Annotated[
    GoogleLoginService,
    Depends(Provide[AuthContainer.google_login]),
]

router = APIRouter(
    prefix="/auth/google",
    tags=["Authentication"],
)


@router.get("/login")
@inject
async def login(
    request: Request,
    google_login: GoogleLoginDep,
) -> RedirectResponse:
    """Redirects to Google's consent screen, which comes back to `GOOGLE_REDIRECT_URI`."""
    # Random `state` bound to this browser via a cookie protects the callback from CSRF.
    state = secrets.token_urlsafe(32)

    response = RedirectResponse(google_login.authorization_url(state))
    response.set_cookie(
        GOOGLE_STATE_COOKIE,
        state,
        max_age=600,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
    )
    return response


@router.get("/callback", response_model=TokenResponse)
@inject
async def callback(
    request: Request,
    code: str,
    state: str,
    response: Response,
    google_login: GoogleLoginDep,
    settings: SettingsDep,
    expected_state: typing.Annotated[str | None, Cookie(alias=GOOGLE_STATE_COOKIE)] = None,
) -> TokenResponse:
    if expected_state is None or not secrets.compare_digest(state, expected_state):
        raise InvalidOAuthStateError

    response.delete_cookie(GOOGLE_STATE_COOKIE)

    tokens = await google_login.login(code)
    return token_response(request, response, settings, tokens)
