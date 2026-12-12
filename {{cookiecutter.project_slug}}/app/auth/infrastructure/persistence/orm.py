import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.auth.domain.roles import ResourceGrant, Role
from app.auth.domain.user import User
from app.shared.infrastructure.persistence.columns import IdMixin
from app.shared.infrastructure.persistence.db import Base


class UserModel(IdMixin, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
    )

    full_name: Mapped[str] = mapped_column(
        String(64),
    )

{% if cookiecutter.__password %}
    hashed_password: Mapped[str | None] = mapped_column(
        String(255),
    )

{% endif %}
{% if cookiecutter.__google %}
    google_subject: Mapped[str | None] = mapped_column(
        String(255),
        unique=True,
    )

{% endif %}
    is_active: Mapped[bool] = mapped_column(
        default=True,
    )

    # Plain string (not a native enum) so adding a role doesn't need an ALTER TYPE migration.
    role: Mapped[str] = mapped_column(
        String(20),
        default=Role.USER,
        server_default=Role.USER,
    )

    token_version: Mapped[int] = mapped_column(
        default=0,
        server_default="0",
    )

    last_login_at: Mapped[datetime.datetime | None] = mapped_column(
        DateTime(timezone=True),
    )

    def to_domain(self) -> User:
        return User(
            id=self.id,
            email=self.email,
            full_name=self.full_name,
{% if cookiecutter.__password %}
            hashed_password=self.hashed_password,
{% endif %}
{% if cookiecutter.__google %}
            google_subject=self.google_subject,
{% endif %}
            is_active=self.is_active,
            role=Role(self.role),
            token_version=self.token_version,
            last_login_at=self.last_login_at,
        )

    @classmethod
    def from_domain(cls, user: User) -> "UserModel":
        return cls(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
{% if cookiecutter.__password %}
            hashed_password=user.hashed_password,
{% endif %}
{% if cookiecutter.__google %}
            google_subject=user.google_subject,
{% endif %}
            is_active=user.is_active,
            role=user.role,
            token_version=user.token_version,
            last_login_at=user.last_login_at,
        )


class ResourceGrantModel(Base):
    __tablename__ = "resource_grants"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )

    resource_type: Mapped[str] = mapped_column(
        String(64),
        primary_key=True,
    )

    resource_id: Mapped[str] = mapped_column(
        String(255),
        primary_key=True,
    )

    def to_domain(self) -> ResourceGrant:
        return ResourceGrant(
            user_id=self.user_id,
            resource_type=self.resource_type,
            resource_id=self.resource_id,
        )

    @classmethod
    def from_domain(cls, grant: ResourceGrant) -> "ResourceGrantModel":
        return cls(
            user_id=grant.user_id,
            resource_type=grant.resource_type,
            resource_id=grant.resource_id,
        )
{% if cookiecutter.__password %}


class AttemptModel(IdMixin, Base):
    """One failed login or sign-up, for rate limits (see `AttemptRepository`)."""

    __tablename__ = "auth_attempts"

    # "login:<email>" or "signup".
    key: Mapped[str] = mapped_column(
        String(320),
        index=True,
    )

    at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        index=True,
    )
{% endif %}
