"""Sessions, whichever way users sign in: who's signed in, refresh and logout."""

from fastapi.testclient import TestClient

from app.auth.infrastructure.security.jwt_token_service import JwtTokenService
from tests.fakes.auth import SignIn


def _refresh_cookie(client: TestClient, tokens: JwtTokenService, user_id: int) -> None:
    """What signing in leaves in the browser."""
    client.cookies.set("refresh_token", tokens.issue_refresh(user_id))


def test_me(client: TestClient, sign_in: SignIn) -> None:
    _, headers = sign_in("ada")

    response = client.get("/auth/me", headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert body.pop("lastLoginAt") is not None
    assert body == {
        "id": 1,
        "email": "ada@example.com",
        "fullName": "ada",
        "isActive": True,
        "role": "user",
    }


def test_me_requires_valid_token(client: TestClient) -> None:
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_refresh_cookie_buys_a_new_access_token(
    client: TestClient,
    sign_in: SignIn,
    token_service: JwtTokenService,
) -> None:
    user_id, _ = sign_in("ada")
    _refresh_cookie(client, token_service, user_id)

    response = client.post("/auth/refresh")

    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["email"] == "ada@example.com"
    # And a fresh cookie, which scripts can't read and other sites can't send.
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=strict" in cookie


def test_refresh_without_cookie_returns_401(client: TestClient) -> None:
    assert client.post("/auth/refresh").status_code == 401


def test_logout_clears_refresh_cookie(
    client: TestClient,
    sign_in: SignIn,
    token_service: JwtTokenService,
) -> None:
    user_id, _ = sign_in("ada")
    _refresh_cookie(client, token_service, user_id)

    response = client.post("/auth/logout")

    assert response.status_code == 204
    assert 'refresh_token=""' in response.headers["set-cookie"]
