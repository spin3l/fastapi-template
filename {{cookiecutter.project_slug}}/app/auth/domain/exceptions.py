{% if cookiecutter.__password %}
import datetime

{% endif %}
from app.shared.domain.exceptions import DomainError


class AuthError(DomainError):
    message = "Authentication error"


class EmailAlreadyRegisteredError(AuthError):
    message = "Email is already registered"


class InvalidTokenError(AuthError):
    message = "Invalid or expired token"


class InactiveUserError(AuthError):
    message = "User is inactive"


class ForbiddenError(AuthError):
    message = "Not enough permissions"


class UserNotFoundError(AuthError):
    message = "User not found"


class CannotChangeOwnRoleError(AuthError):
    message = "You can't change your own role"


class InvalidGrantError(AuthError):
    message = "Only user admins can be granted resources"
{% if cookiecutter.__password %}


# Email and password


class InvalidCredentialsError(AuthError):
    message = "Incorrect email or password"


class TooManyAttemptsError(AuthError):
    message = "Too many attempts. Try again later"

    def __init__(self, retry_after: datetime.timedelta) -> None:
        super().__init__()
        self.retry_after = retry_after
{% endif %}
{% if cookiecutter.__google %}


# Google


class UnverifiedEmailError(AuthError):
    message = "Identity provider email is not verified"


class InvalidOAuthStateError(AuthError):
    message = "Invalid OAuth state"


class IdentityProviderError(AuthError):
    message = "Could not authenticate with the identity provider"
{% endif %}
