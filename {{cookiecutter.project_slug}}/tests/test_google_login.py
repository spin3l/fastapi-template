"""Signing in with Google."""

import pytest
from fastapi.testclient import TestClient

from app.auth.application.google_login import GoogleLoginService
from app.auth.application.ports.google_oauth import GoogleIdentity
from app.auth.domain.exceptions import UnverifiedEmailError
from app.auth.domain.user import User
from tests.fakes.auth import FakeGoogleOAuthClient, InMemoryUserRepository


def _identity(email_verified: bool = True) -> GoogleIdentity:
    return GoogleIdentity(
        subject="google-123",
        email="Ada@Example.com",
        email_verified=email_verified,
        full_name="Ada",
    )


# Service


@pytest.mark.anyio
async def test_first_login_creates_the_user(
    google_login: GoogleLoginService,
    google_oauth: FakeGoogleOAuthClient,
) -> None:
    google_oauth.identities["code"] = _identity()

    tokens = await google_login.login("code")

    user = await google_login.sessions.authenticate(tokens.access)
    assert user.email == "ada@example.com"
    assert user.google_subject == "google-123"
    assert user.last_login_at is not None
{% if cookiecutter.__password %}
    assert user.hashed_password is None
{% endif %}


@pytest.mark.anyio
async def test_login_links_existing_account_by_email(
    google_login: GoogleLoginService,
    google_oauth: FakeGoogleOAuthClient,
    users: InMemoryUserRepository,
) -> None:
    existing = await users.add(User(email="ada@example.com", full_name="Ada"))
    google_oauth.identities["code"] = _identity()

    user = await google_login.sessions.authenticate((await google_login.login("code")).access)

    assert user.id == existing.id
    assert user.google_subject == "google-123"
    assert len(users.users) == 1


@pytest.mark.anyio
async def test_login_finds_the_user_by_google_subject(
    google_login: GoogleLoginService,
    google_oauth: FakeGoogleOAuthClient,
    users: InMemoryUserRepository,
) -> None:
    google_oauth.identities["code"] = _identity()
    first = await google_login.sessions.authenticate((await google_login.login("code")).access)
    # The Google account's email changed; its subject didn't.
    google_oauth.identities["code"] = GoogleIdentity(
        subject="google-123",
        email="ada@new.example.com",
        email_verified=True,
        full_name="Ada",
    )

    again = await google_login.sessions.authenticate((await google_login.login("code")).access)

    assert again.id == first.id
    assert len(users.users) == 1


@pytest.mark.anyio
async def test_login_rejects_unverified_email(
    google_login: GoogleLoginService,
    google_oauth: FakeGoogleOAuthClient,
) -> None:
    google_oauth.identities["code"] = _identity(email_verified=False)

    with pytest.raises(UnverifiedEmailError):
        await google_login.login("code")


# API


def test_login_redirects_with_state_cookie(client: TestClient) -> None:
    response = client.get("/auth/google/login", follow_redirects=False)

    assert response.status_code == 307
    state = response.cookies["google_oauth_state"]
    assert response.headers["location"].endswith(f"state={state}")


def test_callback_issues_tokens(client: TestClient, google_oauth: FakeGoogleOAuthClient) -> None:
    google_oauth.identities["code"] = _identity()
    client.get("/auth/google/login", follow_redirects=False)
    state = client.cookies["google_oauth_state"]

    response = client.get("/auth/google/callback", params={"code": "code", "state": state})

    assert response.status_code == 200, response.text
    assert "refresh_token" in client.cookies
    token = response.json()["access_token"]
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["email"] == "ada@example.com"


def test_callback_rejects_state_mismatch(client: TestClient) -> None:
    client.get("/auth/google/login", follow_redirects=False)

    response = client.get("/auth/google/callback", params={"code": "code", "state": "forged"})

    assert response.status_code == 400


def test_callback_with_bad_code_returns_401(client: TestClient) -> None:
    client.get("/auth/google/login", follow_redirects=False)
    state = client.cookies["google_oauth_state"]

    response = client.get("/auth/google/callback", params={"code": "bad", "state": state})

    assert response.status_code == 401
