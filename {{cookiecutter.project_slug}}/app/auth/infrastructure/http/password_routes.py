import typing

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm

from app.auth.application import PasswordLoginService
from app.auth.infrastructure.di import AuthContainer

from .dependencies import SettingsDep
from .routes import token_response
from .schemas import TokenResponse, UserCreateRequest, UserResponse

PasswordLoginDep = typing.Annotated[
    PasswordLoginService,
    Depends(Provide[AuthContainer.password_login]),
]

# Mounted through `router`, imported from this module: nothing to re-export.
__all__: list[str] = []

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
@inject
async def register(
    user_dto: UserCreateRequest,
    password_login: PasswordLoginDep,
) -> UserResponse:
    user = await password_login.register(
        email=user_dto.email,
        full_name=user_dto.full_name,
        password=user_dto.password,
    )
    return UserResponse.model_validate(user, from_attributes=True)


@router.post("/login", response_model=TokenResponse)
@inject
async def login(
    request: Request,
    response: Response,
    form: typing.Annotated[OAuth2PasswordRequestForm, Depends()],
    password_login: PasswordLoginDep,
    settings: SettingsDep,
) -> TokenResponse:
    """OAuth2 password form (`username` is the email)."""
    tokens = await password_login.login(email=form.username, password=form.password)
    return token_response(request, response, settings, tokens)
