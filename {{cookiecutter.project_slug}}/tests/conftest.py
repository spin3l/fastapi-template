import typing

import pydantic
import pytest
from dependency_injector import providers
from fastapi.testclient import TestClient

from app import di
from app.auth.application.authorization_service import AuthorizationService
{% if cookiecutter.__google %}
from app.auth.application.google_login import GoogleLoginService
{% endif %}
{% if cookiecutter.__password %}
from app.auth.application.password_login import PasswordLoginService
{% endif %}
from app.auth.application.service import AuthService
from app.auth.infrastructure.security.jwt_token_service import JwtTokenService
from app.main import create_app
from app.shared.config import Settings
from tests.fakes.auth import (
    FakeAuthUnitOfWork,
{% if cookiecutter.__google %}
    FakeGoogleOAuthClient,
{% endif %}
{% if cookiecutter.__password %}
    FakePasswordHasher,
{% endif %}
    InMemoryResourceGrantRepository,
    InMemoryUserRepository,
    SignIn,
    make_sign_in,
)
from tests.fakes.features import FakeFeatureFlags
from tests.fakes.groups import FakeGroupsUnitOfWork

# Sorted separately so the import order doesn't depend on the module name.
# isort: split
from tests.fakes.{{ cookiecutter.module_name }} import Fake{{ cookiecutter.__module_class }}UnitOfWork


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def settings() -> Settings:
    return Settings(
        configcat_sdk=pydantic.SecretStr("test"),
        jwt_secret=pydantic.SecretStr("test-secret-that-is-at-least-32-bytes-long"),
{% if cookiecutter.__google %}
        google_client_id="test-client-id",
        google_client_secret=pydantic.SecretStr("test-client-secret"),
{% endif %}
        docs_enabled=True,
    )


@pytest.fixture
def feature_flags() -> FakeFeatureFlags:
    return FakeFeatureFlags()


@pytest.fixture
def users() -> InMemoryUserRepository:
    return InMemoryUserRepository()


@pytest.fixture
def grants() -> InMemoryResourceGrantRepository:
    return InMemoryResourceGrantRepository()


@pytest.fixture
def unit_of_work(
    users: InMemoryUserRepository,
    grants: InMemoryResourceGrantRepository,
) -> FakeAuthUnitOfWork:
    return FakeAuthUnitOfWork(users=users, grants=grants)


@pytest.fixture
def groups() -> FakeGroupsUnitOfWork:
    return FakeGroupsUnitOfWork()


@pytest.fixture
def {{ cookiecutter.module_name }}() -> Fake{{ cookiecutter.__module_class }}UnitOfWork:
    return Fake{{ cookiecutter.__module_class }}UnitOfWork()


@pytest.fixture
def authorization_service(unit_of_work: FakeAuthUnitOfWork) -> AuthorizationService:
    return AuthorizationService(uow=lambda: unit_of_work)


@pytest.fixture
def token_service(settings: Settings) -> JwtTokenService:
    return JwtTokenService(
        secret=settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
        ttl_minutes=settings.jwt_access_token_ttl_minutes,
        refresh_ttl_minutes=settings.jwt_refresh_token_ttl_minutes,
    )


@pytest.fixture
def auth_service(
    unit_of_work: FakeAuthUnitOfWork,
    token_service: JwtTokenService,
) -> AuthService:
    return AuthService(uow=lambda: unit_of_work, tokens=token_service)


@pytest.fixture
def sign_in(users: InMemoryUserRepository, token_service: JwtTokenService) -> SignIn:
    return make_sign_in(users, token_service)
{% if cookiecutter.__password %}


@pytest.fixture
def password_login(
    settings: Settings,
    unit_of_work: FakeAuthUnitOfWork,
    auth_service: AuthService,
) -> PasswordLoginService:
    return PasswordLoginService(
        uow=lambda: unit_of_work,
        password_hasher=FakePasswordHasher(),
        sessions=auth_service,
        login_limit=settings.auth_login_limit,
        login_window=settings.auth_login_window,
        signup_limit=settings.auth_signup_limit,
        signup_window=settings.auth_signup_window,
    )
{% endif %}
{% if cookiecutter.__google %}


@pytest.fixture
def google_oauth() -> FakeGoogleOAuthClient:
    return FakeGoogleOAuthClient()


@pytest.fixture
def google_login(
    unit_of_work: FakeAuthUnitOfWork,
    google_oauth: FakeGoogleOAuthClient,
    auth_service: AuthService,
) -> GoogleLoginService:
    return GoogleLoginService(
        uow=lambda: unit_of_work,
        google=google_oauth,
        sessions=auth_service,
    )
{% endif %}


@pytest.fixture
def client(
    settings: Settings,
    feature_flags: FakeFeatureFlags,
    unit_of_work: FakeAuthUnitOfWork,
{% if cookiecutter.__google %}
    google_oauth: FakeGoogleOAuthClient,
{% endif %}
    groups: FakeGroupsUnitOfWork,
    {{ cookiecutter.module_name }}: Fake{{ cookiecutter.__module_class }}UnitOfWork,
) -> typing.Iterator[TestClient]:
    container = di.Container()
    for resource in (
        container.features.configcat_client,
        container.shared.db_engine,
{% if cookiecutter.__google %}
        container.auth.google_http_client,
{% endif %}
    ):
        resource.override(providers.Object(None))
    container.features.feature_flags.override(providers.Object(feature_flags))
    container.auth.auth_uow.override(providers.Object(lambda: unit_of_work))
{% if cookiecutter.__password %}
    container.auth.password_hasher.override(providers.Object(FakePasswordHasher()))
{% endif %}
{% if cookiecutter.__google %}
    container.auth.google_oauth.override(providers.Object(google_oauth))
{% endif %}
    container.groups.groups_uow.override(providers.Object(lambda: groups))
    container.{{ cookiecutter.module_name }}.{{ cookiecutter.module_name }}_uow.override(
        providers.Object(lambda: {{ cookiecutter.module_name }}),
    )

    app = create_app(settings=settings, container=container)

    with TestClient(app) as test_client:
        yield test_client
