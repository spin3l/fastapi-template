"""Signing up and in with an email and a password, and its rate limits."""

import dataclasses
import datetime

import pytest
from fastapi.testclient import TestClient

from app.auth.application.password_login import PasswordLoginService
from app.auth.domain.exceptions import (
    EmailAlreadyRegisteredError,
    InactiveUserError,
    InvalidCredentialsError,
    TooManyAttemptsError,
)
from app.auth.domain.user import User
from app.shared.config import Settings
from tests.fakes.auth import FakeAuthUnitOfWork, InMemoryUserRepository

PASSWORD = "s3cret-pass"

# The rate limits the app runs with when nothing overrides them.
_FIELDS = Settings.model_fields
LOGIN_LIMIT: int = _FIELDS["auth_login_limit"].default
LOGIN_WINDOW: datetime.timedelta = _FIELDS["auth_login_window"].default
SIGNUP_LIMIT: int = _FIELDS["auth_signup_limit"].default


# Service


@pytest.mark.anyio
async def test_register_normalizes_email_and_hashes_password(
    password_login: PasswordLoginService,
) -> None:
    user = await password_login.register(" Ada@Example.com ", "Ada", PASSWORD)

    assert user.id is not None
    assert user.email == "ada@example.com"
    assert user.hashed_password == f"hashed:{PASSWORD}"


@pytest.mark.anyio
async def test_register_rejects_duplicate_email(password_login: PasswordLoginService) -> None:
    await password_login.register("ada@example.com", "Ada", PASSWORD)

    with pytest.raises(EmailAlreadyRegisteredError):
        await password_login.register("ADA@example.com", "Ada", "other-pass")


@pytest.mark.anyio
async def test_register_commits_its_unit_of_work(
    password_login: PasswordLoginService,
    unit_of_work: FakeAuthUnitOfWork,
) -> None:
    await password_login.register("ada@example.com", "Ada", PASSWORD)

    # One for the counted sign-up attempt (kept even if the sign-up fails), one for the user.
    assert (unit_of_work.commits, unit_of_work.rollbacks) == (2, 0)


@pytest.mark.anyio
async def test_register_rolls_back_when_email_is_taken(
    password_login: PasswordLoginService,
    unit_of_work: FakeAuthUnitOfWork,
) -> None:
    await password_login.register("ada@example.com", "Ada", PASSWORD)

    with pytest.raises(EmailAlreadyRegisteredError):
        await password_login.register("ada@example.com", "Ada", "other-pass")

    assert unit_of_work.rollbacks == 1


@pytest.mark.anyio
async def test_register_rejects_email_taken_by_concurrent_request(
    password_login: PasswordLoginService,
    users: InMemoryUserRepository,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Another request inserted the same email between our check and our insert; the repository
    # turns the unique-constraint violation into the domain error.
    async def add_hits_unique_constraint(user: User) -> User:
        raise EmailAlreadyRegisteredError()

    monkeypatch.setattr(users, "add", add_hits_unique_constraint)

    with pytest.raises(EmailAlreadyRegisteredError):
        await password_login.register("ada@example.com", "Ada", PASSWORD)


@pytest.mark.anyio
async def test_login_returns_tokens_and_records_it(password_login: PasswordLoginService) -> None:
    user = await password_login.register("ada@example.com", "Ada", PASSWORD)
    assert user.last_login_at is None

    tokens = await password_login.login("ada@example.com", PASSWORD)

    signed_in = await password_login.sessions.authenticate(tokens.access)
    assert signed_in.id == user.id
    assert signed_in.last_login_at is not None


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("email", "password"),
    [("ada@example.com", "wrong-pass"), ("nobody@example.com", PASSWORD)],
)
async def test_login_rejects_bad_credentials(
    password_login: PasswordLoginService,
    email: str,
    password: str,
) -> None:
    await password_login.register("ada@example.com", "Ada", PASSWORD)

    with pytest.raises(InvalidCredentialsError):
        await password_login.login(email, password)


@pytest.mark.anyio
async def test_login_rejects_inactive_user(password_login: PasswordLoginService) -> None:
    user = await password_login.register("ada@example.com", "Ada", PASSWORD)
    user.is_active = False

    with pytest.raises(InactiveUserError):
        await password_login.login("ada@example.com", PASSWORD)


@pytest.mark.anyio
async def test_login_fails_for_a_user_without_password(
    password_login: PasswordLoginService,
    users: InMemoryUserRepository,
) -> None:
    await users.add(User(email="ada@example.com", full_name="Ada"))

    with pytest.raises(InvalidCredentialsError):
        await password_login.login("ada@example.com", "anything")


@pytest.mark.anyio
async def test_limits_wear_off_after_their_window(password_login: PasswordLoginService) -> None:
    now = datetime.datetime(2026, 1, 1, tzinfo=datetime.UTC)
    service = dataclasses.replace(password_login, clock=lambda: now)
    await service.register("ada@example.com", "Ada", PASSWORD)
    for _ in range(LOGIN_LIMIT):
        with pytest.raises(InvalidCredentialsError):
            await service.login("ada@example.com", "wrong-password")
    with pytest.raises(TooManyAttemptsError):
        await service.login("ada@example.com", PASSWORD)

    later = dataclasses.replace(
        service,
        clock=lambda: now + LOGIN_WINDOW + datetime.timedelta(seconds=1),
    )
    assert await later.login("ada@example.com", PASSWORD)


# API


def _register(client: TestClient, name: str = "ada") -> int:
    response = client.post(
        "/auth/register",
        json={"email": f"{name}@example.com", "fullName": name, "password": PASSWORD},
    )
    assert response.status_code == 201, response.text
    return int(response.json()["id"])


def _login(client: TestClient, name: str = "ada", password: str = PASSWORD) -> int:
    form = {"username": f"{name}@example.com", "password": password}
    return int(client.post("/auth/login", data=form).status_code)


def test_register_login_and_me(client: TestClient) -> None:
    _register(client)
    response = client.post(
        "/auth/login",
        data={"username": "ada@example.com", "password": PASSWORD},
    )
    assert response.status_code == 200, response.text
    assert response.json()["token_type"] == "bearer"
    assert "refresh_token" in client.cookies
    token = response.json()["access_token"]

    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert me.json()["email"] == "ada@example.com"
    assert me.json()["lastLoginAt"] is not None


def test_register_duplicate_email_returns_409(client: TestClient) -> None:
    _register(client)

    response = client.post(
        "/auth/register",
        json={"email": "ada@example.com", "fullName": "Ada", "password": PASSWORD},
    )

    assert response.status_code == 409


def test_login_with_wrong_password_returns_401(client: TestClient) -> None:
    _register(client)

    response = client.post(
        "/auth/login",
        data={"username": "ada@example.com", "password": "wrong-pass"},
    )

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_registering_cannot_pick_a_role(client: TestClient) -> None:
    response = client.post(
        "/auth/register",
        json={
            "email": "mallory@example.com",
            "fullName": "Mallory",
            "password": PASSWORD,
            "role": "admin",
            "isActive": True,
            "id": 1,
        },
    )
    assert response.status_code == 201, response.text
    assert response.json()["role"] == "user"


def test_too_many_failed_logins_lock_the_email_for_a_while(client: TestClient) -> None:
    _register(client)
    for _ in range(LOGIN_LIMIT):
        assert _login(client, password="wrong-password") == 401
    locked = client.post(
        "/auth/login",
        data={"username": "ada@example.com", "password": PASSWORD},
    )
    assert locked.status_code == 429
    assert int(locked.headers["retry-after"]) == LOGIN_WINDOW.total_seconds()
    # Other accounts are not affected.
    _register(client, "bob")
    assert _login(client, "bob") == 200


def test_unknown_emails_lock_just_the_same(client: TestClient) -> None:
    """Otherwise the lock would tell registered emails apart."""
    codes = [_login(client, "nobody", "wrong-password") for _ in range(LOGIN_LIMIT + 1)]
    assert codes == [401] * LOGIN_LIMIT + [429]


def test_a_successful_login_clears_the_failures(client: TestClient) -> None:
    _register(client)
    for _ in range(LOGIN_LIMIT - 1):
        _login(client, password="wrong-password")
    assert _login(client) == 200
    for _ in range(LOGIN_LIMIT - 1):
        _login(client, password="wrong-password")
    assert _login(client) == 200


def test_sign_ups_are_limited_app_wide(client: TestClient) -> None:
    def sign_up(i: int) -> int:
        body = {"email": f"user{i}@example.com", "fullName": "U", "password": PASSWORD}
        return int(client.post("/auth/register", json=body).status_code)

    # Probing a taken email counts too.
    assert sign_up(0) == 201
    assert sign_up(0) == 409
    assert [sign_up(i) for i in range(1, SIGNUP_LIMIT - 1)] == [201] * (SIGNUP_LIMIT - 2)
    assert sign_up(SIGNUP_LIMIT) == 429
