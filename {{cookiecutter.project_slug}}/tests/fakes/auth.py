import collections.abc
import dataclasses
import datetime
import itertools
import typing

{% if cookiecutter.__password %}
from app.auth.application.ports.attempt_repository import AttemptRepository
{% endif %}
{% if cookiecutter.__google %}
from app.auth.application.ports.google_oauth import GoogleIdentity, GoogleOAuthClient
{% endif %}
{% if cookiecutter.__password %}
from app.auth.application.ports.password_hasher import PasswordHasher
{% endif %}
from app.auth.application.ports.resource_grant_repository import ResourceGrantRepository
from app.auth.application.ports.token_service import TokenService
from app.auth.application.ports.unit_of_work import AuthUnitOfWork
from app.auth.application.ports.user_repository import UserRepository
{% if cookiecutter.__google %}
from app.auth.domain.exceptions import IdentityProviderError
{% endif %}
from app.auth.domain.roles import ResourceGrant, Role
from app.auth.domain.user import User
from tests.fakes.shared import InMemoryUnitOfWork


@dataclasses.dataclass
class InMemoryUserRepository(UserRepository):
    users: dict[int, User] = dataclasses.field(default_factory=dict)
    _ids: "itertools.count[int]" = dataclasses.field(default_factory=lambda: itertools.count(1))

    def put(self, user: User) -> User:
        """`add`, for tests that set users up outside an event loop."""
        user.id = next(self._ids)
        self.users[user.id] = user
        return user

    @typing.override
    async def get_by_id(self, user_id: int) -> User | None:
        return self.users.get(user_id)

    @typing.override
    async def get_by_email(self, email: str) -> User | None:
        return next((u for u in self.users.values() if u.email == email), None)

    @typing.override
    async def get_many(self, user_ids: collections.abc.Collection[int]) -> list[User]:
        return [self.users[i] for i in sorted(set(user_ids)) if i in self.users]
{% if cookiecutter.__google %}

    @typing.override
    async def get_by_google_subject(self, subject: str) -> User | None:
        return next((u for u in self.users.values() if u.google_subject == subject), None)
{% endif %}

    @typing.override
    async def add(self, user: User) -> User:
        return self.put(user)

    @typing.override
    async def update(self, user: User) -> User:
        assert user.id is not None
        self.users[user.id] = user
        return user


@dataclasses.dataclass
class InMemoryResourceGrantRepository(ResourceGrantRepository):
    grants: set[ResourceGrant] = dataclasses.field(default_factory=set)

    @typing.override
    async def exists(self, grant: ResourceGrant) -> bool:
        return grant in self.grants

    @typing.override
    async def list_for_user(self, user_id: int) -> list[ResourceGrant]:
        return sorted(
            (g for g in self.grants if g.user_id == user_id),
            key=lambda g: (g.resource_type, g.resource_id),
        )

    @typing.override
    async def list_user_ids_for_resource(self, resource_type: str, resource_id: str) -> list[int]:
        return sorted(
            g.user_id
            for g in self.grants
            if g.resource_type == resource_type and g.resource_id == resource_id
        )

    @typing.override
    async def add(self, grant: ResourceGrant) -> None:
        self.grants.add(grant)

    @typing.override
    async def delete(self, grant: ResourceGrant) -> None:
        self.grants.discard(grant)

    @typing.override
    async def delete_for_user(self, user_id: int) -> None:
        self.grants = {g for g in self.grants if g.user_id != user_id}

    @typing.override
    async def delete_for_resource(self, resource_type: str, resource_id: str) -> None:
        self.grants = {
            g
            for g in self.grants
            if (g.resource_type, g.resource_id) != (resource_type, resource_id)
        }
{% if cookiecutter.__password %}


@dataclasses.dataclass
class InMemoryAttemptRepository(AttemptRepository):
    attempts: list[tuple[str, datetime.datetime]] = dataclasses.field(default_factory=list)

    @typing.override
    async def count_since(self, key: str, since: datetime.datetime) -> int:
        return sum(1 for k, at in self.attempts if k == key and at >= since)

    @typing.override
    async def add(self, key: str, at: datetime.datetime) -> None:
        self.attempts.append((key, at))

    @typing.override
    async def clear(self, key: str) -> None:
        self.attempts = [(k, at) for k, at in self.attempts if k != key]

    @typing.override
    async def prune(self, before: datetime.datetime) -> None:
        self.attempts = [(k, at) for k, at in self.attempts if at >= before]
{% endif %}


@dataclasses.dataclass
class FakeAuthUnitOfWork(InMemoryUnitOfWork, AuthUnitOfWork):
    users: InMemoryUserRepository
    grants: InMemoryResourceGrantRepository = dataclasses.field(
        default_factory=InMemoryResourceGrantRepository,
    )
{% if cookiecutter.__password %}
    attempts: InMemoryAttemptRepository = dataclasses.field(
        default_factory=InMemoryAttemptRepository,
    )
{% endif %}
{% if cookiecutter.__password %}


class FakePasswordHasher(PasswordHasher):
    @typing.override
    async def hash(self, password: str) -> str:
        return f"hashed:{password}"

    @typing.override
    async def verify(self, password: str, hashed_password: str) -> bool:
        return hashed_password == f"hashed:{password}"
{% endif %}
{% if cookiecutter.__google %}


@dataclasses.dataclass
class FakeGoogleOAuthClient(GoogleOAuthClient):
    identities: dict[str, GoogleIdentity] = dataclasses.field(default_factory=dict)

    @typing.override
    def authorization_url(self, state: str) -> str:
        return f"https://accounts.google.test/auth?state={state}"

    @typing.override
    async def fetch_identity(self, code: str) -> GoogleIdentity:
        try:
            return self.identities[code]
        except KeyError:
            raise IdentityProviderError() from None
{% endif %}


class SignIn(typing.Protocol):
    def __call__(self, name: str, role: Role = Role.USER) -> tuple[int, dict[str, str]]:
        """Signs `<name>@example.com` in; returns their id and `Authorization` headers."""
        ...


def make_sign_in(users: InMemoryUserRepository, tokens: TokenService) -> SignIn:
    """Signs users in whatever the sign-in method: stores them in the fake repository and issues
    their access token, as a successful sign-in would."""

    def sign_in(name: str, role: Role = Role.USER) -> tuple[int, dict[str, str]]:
        user = users.put(
            User(
                email=f"{name}@example.com",
                full_name=name,
                role=role,
                last_login_at=datetime.datetime.now(datetime.UTC),
            ),
        )
        assert user.id is not None
        token = tokens.issue(user.id, user.token_version)
        return user.id, {"Authorization": f"Bearer {token}"}

    return sign_in
