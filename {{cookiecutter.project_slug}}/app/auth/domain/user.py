import dataclasses
import datetime

from app.auth.domain.exceptions import ForbiddenError, InactiveUserError
from app.auth.domain.roles import Role


@dataclasses.dataclass(slots=True)
class User:
    email: str
    full_name: str
{% if cookiecutter.__password %}
    # None for accounts that never set a password.
    hashed_password: str | None = None
{% endif %}
{% if cookiecutter.__google %}
    # The Google account's stable id (`sub`), once the user has signed in with Google.
    google_subject: str | None = None
{% endif %}
    is_active: bool = True
    role: Role = Role.USER
    # In every token issued to the user; bumped to revoke them all (see `revoke_tokens`).
    token_version: int = 0
    # When they last signed in; None if never.
    last_login_at: datetime.datetime | None = None
    id: int | None = None

    def ensure_can_login(self) -> None:
        if not self.is_active:
            raise InactiveUserError()

    def ensure_admin(self) -> None:
        if self.role is not Role.ADMIN:
            raise ForbiddenError()

    def revoke_tokens(self) -> None:
        """Every access and refresh token issued so far stops working."""
        self.token_version += 1

    def record_login(self, at: datetime.datetime) -> None:
        self.last_login_at = at
{% if cookiecutter.__google %}

    def link_google_account(self, subject: str) -> None:
        self.google_subject = subject
{% endif %}


def normalize_email(email: str) -> str:
    return email.strip().lower()
