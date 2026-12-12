from fastapi import FastAPI, status

from app.auth.domain import exceptions
from app.shared.infrastructure.http.errors import register_domain_errors

_STATUS_CODES: dict[type[Exception], int] = {
    exceptions.EmailAlreadyRegisteredError: status.HTTP_409_CONFLICT,
    exceptions.InactiveUserError: status.HTTP_403_FORBIDDEN,
    exceptions.ForbiddenError: status.HTTP_403_FORBIDDEN,
    exceptions.UserNotFoundError: status.HTTP_404_NOT_FOUND,
    exceptions.CannotChangeOwnRoleError: status.HTTP_400_BAD_REQUEST,
    exceptions.InvalidGrantError: status.HTTP_400_BAD_REQUEST,
{% if cookiecutter.__password %}
    exceptions.TooManyAttemptsError: status.HTTP_429_TOO_MANY_REQUESTS,
{% endif %}
{% if cookiecutter.__google %}
    exceptions.InvalidOAuthStateError: status.HTTP_400_BAD_REQUEST,
    exceptions.UnverifiedEmailError: status.HTTP_403_FORBIDDEN,
{% endif %}
}


def _headers(status_code: int, exc: Exception) -> dict[str, str] | None:
    if status_code == status.HTTP_401_UNAUTHORIZED:
        return {"WWW-Authenticate": "Bearer"}
{% if cookiecutter.__password %}
    if isinstance(exc, exceptions.TooManyAttemptsError):
        return {"Retry-After": str(int(exc.retry_after.total_seconds()))}
{% endif %}
    return None


def register_exception_handlers(app: FastAPI) -> None:
    # Anything unmapped (bad credentials, bad token) is a 401.
    register_domain_errors(
        app,
        exceptions.AuthError,
        _STATUS_CODES,
        default=status.HTTP_401_UNAUTHORIZED,
        headers=_headers,
    )
