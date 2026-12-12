"""The example group-shared model: members read it, writing needs its permission."""

import pytest
from fastapi.testclient import TestClient

from app.auth.domain.roles import Role
from app.features.domain.constants import Features
from tests.fakes.auth import SignIn
from tests.fakes.features import FakeFeatureFlags

# Sorted separately so the import order doesn't depend on the module name.
# isort: split
from app.{{ cookiecutter.module_name }}.domain import permissions

Headers = dict[str, str]


@pytest.fixture
def enabled(feature_flags: FakeFeatureFlags) -> None:
    feature_flags.flags[Features.{{ cookiecutter.module_name.upper() }}] = True


def _group(client: TestClient, admin: Headers) -> str:
    """A new group's URL for the model."""
    response = client.post("/groups/", json={"name": "Team"}, headers=admin)
    assert response.status_code == 201, response.text
    return f"/groups/{response.json()['id']}/{{ cookiecutter.module_name }}"


def _member(
    client: TestClient,
    sign_in: SignIn,
    admin: Headers,
    url: str,
    name: str,
    *permissions: str,
) -> Headers:
    """Signs in a plain user and adds them, with `permissions`, to the group behind `url`."""
    user_id, headers = sign_in(name)
    members = url.rsplit("/", 1)[0] + "/members"
    response = client.post(members, json={"email": f"{name}@example.com"}, headers=admin)
    assert response.status_code == 201, response.text
    response = client.put(
        f"{members}/{user_id}/permissions",
        json={"permissions": list(permissions)},
        headers=admin,
    )
    assert response.status_code == 200, response.text
    return headers


def test_hidden_when_feature_disabled(client: TestClient, sign_in: SignIn) -> None:
    _, admin = sign_in("admin", Role.ADMIN)
    url = _group(client, admin)

    response = client.get(f"{url}/", headers=admin)

    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found", "code": "not_found"}


@pytest.mark.usefixtures("enabled")
def test_admin_creates_reads_updates_and_deletes(client: TestClient, sign_in: SignIn) -> None:
    admin_id, admin = sign_in("admin", Role.ADMIN)
    url = _group(client, admin)

    created = client.post(f"{url}/", json={"name": " First ", "value": 1}, headers=admin)

    assert created.status_code == 201, created.text
    body = created.json()
    assert (body["name"], body["value"], body["createdBy"]) == ("First", 1, admin_id)
    item = f"{url}/{body['id']}"
    assert client.get(item, headers=admin).json()["name"] == "First"

    updated = client.put(item, json={"name": "Renamed", "value": 2}, headers=admin)
    assert updated.status_code == 200, updated.text
    assert (updated.json()["name"], updated.json()["value"]) == ("Renamed", 2)

    assert client.delete(item, headers=admin).status_code == 204
    assert client.get(item, headers=admin).status_code == 404
    assert client.get(f"{url}/", headers=admin).json() == []


@pytest.mark.usefixtures("enabled")
def test_members_read_but_write_only_with_the_permission(
    client: TestClient,
    sign_in: SignIn,
) -> None:
    _, admin = sign_in("admin", Role.ADMIN)
    url = _group(client, admin)
    client.post(f"{url}/", json={"name": "Shared"}, headers=admin)
    reader = _member(client, sign_in, admin, url, "reader")
    writer = _member(client, sign_in, admin, url, "writer", permissions.Permission.WRITE)

    assert [i["name"] for i in client.get(f"{url}/", headers=reader).json()] == ["Shared"]
    assert client.post(f"{url}/", json={"name": "Mine"}, headers=reader).status_code == 403
    assert client.post(f"{url}/", json={"name": "Mine"}, headers=writer).status_code == 201


@pytest.mark.usefixtures("enabled")
def test_outsiders_see_nothing(client: TestClient, sign_in: SignIn) -> None:
    _, admin = sign_in("admin", Role.ADMIN)
    _, outsider = sign_in("outsider")
    url = _group(client, admin)

    assert client.get(f"{url}/", headers=outsider).status_code in (403, 404)
    assert client.get(f"{url}/").status_code == 401


@pytest.mark.usefixtures("enabled")
def test_names_are_unique_per_group(client: TestClient, sign_in: SignIn) -> None:
    _, admin = sign_in("admin", Role.ADMIN)
    url = _group(client, admin)
    assert client.post(f"{url}/", json={"name": "Same"}, headers=admin).status_code == 201

    response = client.post(f"{url}/", json={"name": "Same"}, headers=admin)

    assert response.status_code == 409
    assert response.json()["code"] == "conflict"


@pytest.mark.usefixtures("enabled")
def test_pages_and_bulk_deletes(client: TestClient, sign_in: SignIn) -> None:
    _, admin = sign_in("admin", Role.ADMIN)
    url = _group(client, admin)
    ids = [
        client.post(f"{url}/", json={"name": name}, headers=admin).json()["id"]
        for name in ("c", "a", "b")
    ]

    first = client.get(f"{url}/page", params={"limit": 2}, headers=admin)
    assert first.status_code == 200, first.text
    cursor = first.json()["pagination"]["nextCursor"]
    rest = client.get(f"{url}/page", params={"limit": 2, "cursor": cursor}, headers=admin)
    pages = [first.json()["data"], rest.json()["data"]]
    assert [len(page) for page in pages] == [2, 1]
    assert sorted(i["name"] for page in pages for i in page) == ["a", "b", "c"]
    bad = client.get(f"{url}/page", params={"cursor": "not-a-cursor"}, headers=admin)
    assert bad.status_code == 400

    deleted = client.post(f"{url}/bulk-delete", json={"ids": ids}, headers=admin)
    assert deleted.json() == {"deleted": 3}
