"""Security checks across every endpoint: who may call what, and which tokens pass.

The route sweep walks the OpenAPI schema, so a new route that forgets its guard fails here unless
it is added to `PUBLIC` or `ANY_SIGNED_IN` on purpose.
"""

import datetime
import re

import jwt
import pydantic
import pytest
from fastapi.testclient import TestClient

from app.auth.domain.roles import Role
from app.auth.infrastructure.security.jwt_token_service import JwtTokenService
from app.features.domain.constants import Features
from app.shared.config import Settings
from tests.fakes.auth import InMemoryUserRepository, SignIn
from tests.fakes.features import FakeFeatureFlags

# Anyone, signed in or not.
# `/health` and `/ready` are public too, but left out of the OpenAPI schema the sweep reads.
PUBLIC = {
{% if cookiecutter.__password %}
    ("POST", "/auth/register"),
    ("POST", "/auth/login"),
{% endif %}
{% if cookiecutter.__google %}
    ("GET", "/auth/google/login"),
    ("GET", "/auth/google/callback"),
{% endif %}
    ("POST", "/auth/refresh"),
    ("POST", "/auth/logout"),
}

# Any signed-in user, whatever their role.
ANY_SIGNED_IN = {
    ("GET", "/auth/me"),
    ("GET", "/groups/mine"),
}


@pytest.fixture(autouse=True)
def _enable_features(feature_flags: FakeFeatureFlags) -> None:
    """Every feature on, so a gated route answers for its guard, not for its flag."""
    for feature in Features:
        feature_flags.flags[feature] = True


def _routes(client: TestClient) -> list[tuple[str, str]]:
    """Every API route, from the OpenAPI schema (included routers nest in `app.routes`)."""
    paths = client.get("/openapi.json").json()["paths"]
    return sorted((method.upper(), path) for path, ops in paths.items() for method in ops)


def _fill(path: str) -> str:
    """Path params filled in with placeholder values."""
    return re.sub(r"\{[a-z_]+\}", "1", path)


def test_the_public_lists_name_real_routes(client: TestClient) -> None:
    routes = set(_routes(client))
    assert (PUBLIC | ANY_SIGNED_IN) - routes == set()


def test_every_other_route_needs_a_token(client: TestClient) -> None:
    unguarded = [
        f"{method} {path} -> {status}"
        for method, path in _routes(client)
        if (method, path) not in PUBLIC
        and (status := client.request(method, _fill(path)).status_code) != 401
    ]
    assert unguarded == []


def test_a_plain_user_gets_nothing_else(client: TestClient, sign_in: SignIn) -> None:
    """A signed-in user with the plain `user` role: refused (or not found), never served."""
    _, plain = sign_in("nobody")
    # Valid enough for the routes that check the role after the body.
    body = {"role": "user", "resourceType": "x", "resourceId": "1", "value": 1}
    served = [
        f"{method} {path} -> {status}"
        for method, path in _routes(client)
        if (method, path) not in PUBLIC | ANY_SIGNED_IN
        and (
            status := client.request(
                method,
                _fill(path),
                headers=plain,
                json=None if method == "GET" else body,
            ).status_code
        )
        not in (403, 404)
    ]
    assert served == []


# Tokens


def _token(settings: Settings, **claims: object) -> str:
    now = datetime.datetime.now(datetime.UTC)
    payload = {
        "sub": "1",
        "iss": "{{ cookiecutter.project_slug }}",
        "typ": "access",
        "iat": now,
        "exp": now + datetime.timedelta(minutes=5),
        **claims,
    }
    return jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm="HS256")


def _me(client: TestClient, token: str) -> int:
    return int(client.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code)


def test_a_well_formed_token_passes(
    client: TestClient,
    sign_in: SignIn,
    settings: Settings,
) -> None:
    user_id, _ = sign_in("alice")
    assert _me(client, _token(settings, sub=str(user_id))) == 200


@pytest.mark.parametrize(
    "claims",
    [
        {"typ": "refresh"},
        {"iss": "someone-else"},
        {"exp": datetime.datetime(2000, 1, 1, tzinfo=datetime.UTC)},
        {"sub": "not-a-number"},
    ],
    ids=["refresh-as-access", "wrong-issuer", "expired", "bad-subject"],
)
def test_tokens_with_wrong_claims_are_refused(
    client: TestClient,
    sign_in: SignIn,
    settings: Settings,
    claims: dict[str, object],
) -> None:
    user_id, _ = sign_in("alice")
    assert _me(client, _token(settings, **{"sub": str(user_id), **claims})) == 401


def test_unsigned_and_foreign_tokens_are_refused(
    client: TestClient,
    sign_in: SignIn,
) -> None:
    user_id, _ = sign_in("alice")
    claims = {
        "sub": str(user_id),
        "iss": "{{ cookiecutter.project_slug }}",
        "typ": "access",
        "iat": 0,
        "exp": 2**31,
    }
    unsigned = jwt.encode(claims, key="", algorithm="none")
    foreign = jwt.encode(claims, "another-secret-that-is-also-32-bytes-long", algorithm="HS256")
    assert _me(client, unsigned) == 401
    assert _me(client, foreign) == 401


def test_a_token_stops_working_when_its_user_goes(
    client: TestClient,
    users: InMemoryUserRepository,
    sign_in: SignIn,
) -> None:
    user_id, headers = sign_in("alice")
    users.users[user_id].is_active = False
    assert client.get("/auth/me", headers=headers).status_code in (401, 403)
    del users.users[user_id]
    assert client.get("/auth/me", headers=headers).status_code == 401


def test_a_role_change_applies_to_tokens_already_issued(
    client: TestClient,
    users: InMemoryUserRepository,
    sign_in: SignIn,
) -> None:
    user_id, headers = sign_in("alice", Role.ADMIN)
    assert client.get(f"/users/{user_id}/grants", headers=headers).status_code == 200
    users.users[user_id].role = Role.USER
    assert client.get(f"/users/{user_id}/grants", headers=headers).status_code == 403


def test_a_refresh_token_dies_at_logout(
    client: TestClient,
    sign_in: SignIn,
    token_service: JwtTokenService,
) -> None:
    user_id, headers = sign_in("alice")
    stolen = token_service.issue_refresh(user_id)
    client.cookies.set("refresh_token", stolen)
    assert client.post("/auth/logout").status_code == 204
    client.cookies.clear()
    client.cookies.set("refresh_token", stolen)
    assert client.post("/auth/refresh").status_code == 401
    # The access token from before (another tab, another device) stops working too.
    assert client.get("/auth/me", headers=headers).status_code == 401


def test_logout_without_a_valid_cookie_still_signs_out(client: TestClient) -> None:
    assert client.post("/auth/logout").status_code == 204
    client.cookies.set("refresh_token", "garbage")
    assert client.post("/auth/logout").status_code == 204


# Privilege escalation


def test_user_admins_cannot_raise_their_own_role_or_grants(
    client: TestClient,
    sign_in: SignIn,
) -> None:
    user_id, user_admin = sign_in("ua", Role.USER_ADMIN)
    role = client.patch(f"/users/{user_id}/role", json={"role": "admin"}, headers=user_admin)
    assert role.status_code == 403
    grant = client.post(
        f"/users/{user_id}/grants",
        json={"resourceType": "x", "resourceId": "1"},
        headers=user_admin,
    )
    assert grant.status_code == 403


# Configuration


def test_api_docs_are_off_unless_turned_on(settings: Settings) -> None:
    fields = settings.model_dump(exclude={"docs_enabled"})
    # Without `.env`, which `.env.example` (copied at generation) turns docs on in.
    assert Settings(_env_file=None, **fields).docs_enabled is False


def test_short_jwt_secrets_are_refused(settings: Settings) -> None:
    fields = settings.model_dump(exclude={"jwt_secret"})
    with pytest.raises(pydantic.ValidationError, match="32 bytes"):
        Settings(**fields, jwt_secret=pydantic.SecretStr("short"))
