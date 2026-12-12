"""The auth module's providers: users, roles, grants, tokens and sign-in."""

import collections.abc

{% if cookiecutter.__google %}
import httpx
{% endif %}
from dependency_injector import containers, providers

from app.auth.application import (
    AuthorizationService,
    AuthService,
{% if cookiecutter.__google %}
    GoogleLoginService,
{% endif %}
{% if cookiecutter.__password %}
    PasswordLoginService,
{% endif %}
    UserLookup,
)
from app.auth.application.ports import (
    AuthUnitOfWork,
{% if cookiecutter.__google %}
    GoogleOAuthClient,
{% endif %}
{% if cookiecutter.__password %}
    PasswordHasher,
{% endif %}
    TokenService,
)
{% if cookiecutter.__google %}
from app.auth.infrastructure.google import GoogleOAuthHttpClient, create_http_client
{% endif %}
from app.auth.infrastructure.persistence import SqlAlchemyAuthUnitOfWork
from app.auth.infrastructure.security import (
    JwtTokenService,
{% if cookiecutter.__password %}
    PwdlibPasswordHasher,
{% endif %}
)
from app.shared.infrastructure import unit_of_work


class AuthContainer(containers.DeclarativeContainer):
    shared = providers.DependenciesContainer()

    auth_uow: providers.Factory[collections.abc.Callable[[], AuthUnitOfWork]] = unit_of_work(
        SqlAlchemyAuthUnitOfWork,
        shared.session_factory,
    )

    token_service: providers.Singleton[TokenService] = providers.Singleton(
        JwtTokenService,
        secret=shared.settings.provided.jwt_secret,
        algorithm=shared.settings.provided.jwt_algorithm,
        ttl_minutes=shared.settings.provided.jwt_access_token_ttl_minutes,
        refresh_ttl_minutes=shared.settings.provided.jwt_refresh_token_ttl_minutes,
    )

    auth_service: providers.Factory[AuthService] = providers.Factory(
        AuthService,
        uow=auth_uow,
        tokens=token_service,
    )
{% if cookiecutter.__password %}

    password_hasher: providers.Singleton[PasswordHasher] = providers.Singleton(
        PwdlibPasswordHasher,
    )

    password_login: providers.Factory[PasswordLoginService] = providers.Factory(
        PasswordLoginService,
        uow=auth_uow,
        password_hasher=password_hasher,
        sessions=auth_service,
        login_limit=shared.settings.provided.auth_login_limit,
        login_window=shared.settings.provided.auth_login_window,
        signup_limit=shared.settings.provided.auth_signup_limit,
        signup_window=shared.settings.provided.auth_signup_window,
    )
{% endif %}
{% if cookiecutter.__google %}

    google_http_client: providers.Resource[httpx.AsyncClient] = providers.Resource(
        create_http_client,
        timeout_seconds=shared.settings.provided.google_timeout_seconds,
    )

    google_oauth: providers.Singleton[GoogleOAuthClient] = providers.Singleton(
        GoogleOAuthHttpClient,
        http=google_http_client,
        client_id=shared.settings.provided.google_client_id,
        client_secret=shared.settings.provided.google_client_secret,
        redirect_uri=shared.settings.provided.google_redirect_uri,
        authorization_endpoint=shared.settings.provided.google_authorization_url,
        token_url=shared.settings.provided.google_token_url,
        jwks_url=shared.settings.provided.google_jwks_url,
        issuers=shared.settings.provided.google_issuers,
    )

    google_login: providers.Factory[GoogleLoginService] = providers.Factory(
        GoogleLoginService,
        uow=auth_uow,
        google=google_oauth,
        sessions=auth_service,
    )
{% endif %}

    authorization_service: providers.Factory[AuthorizationService] = providers.Factory(
        AuthorizationService,
        uow=auth_uow,
    )

    user_lookup: providers.Factory[UserLookup] = providers.Factory(UserLookup, uow=auth_uow)
