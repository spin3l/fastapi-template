from fastapi.testclient import TestClient

from app.auth.domain.roles import Role
from tests.fakes.auth import InMemoryUserRepository, SignIn


def _create_group(client: TestClient, admin: dict[str, str], name: str) -> int:
    response = client.post("/groups/", json={"name": name}, headers=admin)
    assert response.status_code == 201, response.text
    return int(response.json()["id"])


def test_admin_creates_lists_and_deletes_groups(client: TestClient, sign_in: SignIn) -> None:
    _, admin = sign_in("admin", Role.ADMIN)

    group_id = _create_group(client, admin, "  Sales   team ")

    assert client.get("/groups/", headers=admin).json() == [
        {"id": group_id, "name": "Sales team", "members": [], "roles": []},
    ]
    assert client.post("/groups/", json={"name": "Sales team"}, headers=admin).status_code == 409

    assert client.delete(f"/groups/{group_id}", headers=admin).status_code == 204
    assert client.get("/groups/", headers=admin).json() == []
    assert client.get(f"/groups/{group_id}", headers=admin).status_code == 404


def test_only_admins_create_or_delete(client: TestClient, sign_in: SignIn) -> None:
    _, admin = sign_in("admin", Role.ADMIN)
    _, user_admin = sign_in("ua", Role.USER_ADMIN)
    group_id = _create_group(client, admin, "Guides")

    assert client.post("/groups/", json={"name": "X"}, headers=user_admin).status_code == 403
    assert client.delete(f"/groups/{group_id}", headers=user_admin).status_code == 403


def test_plain_user_cannot_list_groups(client: TestClient, sign_in: SignIn) -> None:
    _, ada = sign_in("ada")

    assert client.get("/groups/", headers=ada).status_code == 403
    assert client.get("/groups/").status_code == 401


def test_group_admin_manages_only_their_groups(client: TestClient, sign_in: SignIn) -> None:
    _, admin = sign_in("admin", Role.ADMIN)
    ua_id, user_admin = sign_in("ua")
    ada_id, _ = sign_in("ada")
    mine = _create_group(client, admin, "Mine")
    other = _create_group(client, admin, "Other")

    # Making a plain user a group admin promotes them to user_admin.
    response = client.post(f"/groups/{mine}/admins", json={"userId": ua_id}, headers=admin)
    assert response.status_code == 201, response.text
    assert response.json()["role"] == "user_admin"
    assert [u["id"] for u in client.get(f"/groups/{mine}/admins", headers=admin).json()] == [ua_id]

    assert [g["id"] for g in client.get("/groups/", headers=user_admin).json()] == [mine]

    url = f"/groups/{mine}/members"
    response = client.post(url, json={"email": "ADA@example.com"}, headers=user_admin)
    assert response.status_code == 201, response.text
    member = response.json()
    # Ada has signed in, so it's set.
    assert member.pop("lastLoginAt") is not None
    assert member == {
        "userId": ada_id,
        "email": "ada@example.com",
        "fullName": "ada",
        "permissions": [],
        "roleId": None,
    }
    members = client.get(f"/groups/{mine}", headers=user_admin).json()["members"]
    assert [m["userId"] for m in members] == [ada_id]

    assert client.delete(f"{url}/{ada_id}", headers=user_admin).status_code == 204
    assert client.get(f"/groups/{mine}", headers=user_admin).json()["members"] == []

    # No grant for the other group.
    assert client.get(f"/groups/{other}", headers=user_admin).status_code == 403
    response = client.post(
        f"/groups/{other}/members", json={"email": "ada@example.com"}, headers=user_admin
    )
    assert response.status_code == 403
    # Group admins can't pick other group admins.
    assert client.get(f"/groups/{mine}/admins", headers=user_admin).status_code == 403


def test_group_admin_renames_only_their_groups(client: TestClient, sign_in: SignIn) -> None:
    _, admin = sign_in("admin", Role.ADMIN)
    ua_id, user_admin = sign_in("ua")
    _, ada = sign_in("ada")
    mine = _create_group(client, admin, "Mine")
    other = _create_group(client, admin, "Other")
    client.post(f"/groups/{mine}/admins", json={"userId": ua_id}, headers=admin)

    response = client.put(f"/groups/{mine}", json={"name": "  Renamed   one "}, headers=user_admin)
    assert response.status_code == 200, response.text
    assert response.json()["name"] == "Renamed one"
    assert client.get("/groups/mine", headers=user_admin).json()[0]["name"] == "Renamed one"

    # Keeping its own name is fine; taking another group's is a conflict.
    def rename(group_id: int, name: str, headers: dict[str, str]) -> int:
        response = client.put(f"/groups/{group_id}", json={"name": name}, headers=headers)
        return int(response.status_code)

    # Keeping its own name is fine; taking another group's is a conflict.
    assert rename(mine, "Renamed one", admin) == 200
    assert rename(mine, "Other", admin) == 409
    assert rename(mine, "  ", admin) == 422

    assert rename(other, "X", user_admin) == 403
    assert rename(mine, "X", ada) == 403
    assert rename(other, "Admin's", admin) == 200


def test_removing_group_admin_revokes_access(client: TestClient, sign_in: SignIn) -> None:
    _, admin = sign_in("admin", Role.ADMIN)
    ua_id, user_admin = sign_in("ua", Role.USER_ADMIN)
    group_id = _create_group(client, admin, "Guides")
    client.post(f"/groups/{group_id}/admins", json={"userId": ua_id}, headers=admin)

    assert client.delete(f"/groups/{group_id}/admins/{ua_id}", headers=admin).status_code == 204

    assert client.get("/groups/", headers=user_admin).json() == []
    assert client.get(f"/groups/{group_id}", headers=user_admin).status_code == 403


def test_add_unknown_member_returns_404(client: TestClient, sign_in: SignIn) -> None:
    _, admin = sign_in("admin", Role.ADMIN)
    group_id = _create_group(client, admin, "Guides")

    response = client.post(
        f"/groups/{group_id}/members", json={"email": "nobody@example.com"}, headers=admin
    )

    assert response.status_code == 404
    assert "sign in once" in response.json()["detail"]


def test_admin_cannot_be_made_group_admin(client: TestClient, sign_in: SignIn) -> None:
    _, admin = sign_in("admin", Role.ADMIN)
    other_admin_id, _ = sign_in("boss", Role.ADMIN)
    group_id = _create_group(client, admin, "Guides")

    response = client.post(
        f"/groups/{group_id}/admins", json={"userId": other_admin_id}, headers=admin
    )

    assert response.status_code == 400


def test_deleting_a_group_keeps_its_users_and_drops_their_grant(
    client: TestClient, users: InMemoryUserRepository, sign_in: SignIn
) -> None:
    _, admin = sign_in("admin", Role.ADMIN)
    ga_id, group_admin = sign_in("ga")
    member_id, member = sign_in("member")
    group_id = _create_group(client, admin, "Guides")
    other_id = _create_group(client, admin, "Other")
    for email in ("ga@example.com", "member@example.com"):
        client.post(f"/groups/{group_id}/members", json={"email": email}, headers=admin)
    for gid in (group_id, other_id):
        client.post(f"/groups/{gid}/admins", json={"userId": ga_id}, headers=admin)

    assert client.delete(f"/groups/{group_id}", headers=admin).status_code == 204

    # Accounts and roles stay; only the grant on the deleted group goes.
    assert users.users[member_id].role is Role.USER
    assert users.users[ga_id].role is Role.USER_ADMIN
    grants = client.get(f"/users/{ga_id}/grants", headers=admin).json()
    assert [g["resourceId"] for g in grants] == [str(other_id)]
    assert client.get("/auth/me", headers=member).status_code == 200
    assert client.get("/groups/mine", headers=member).json() == []
    assert [g["id"] for g in client.get("/groups/mine", headers=group_admin).json()] == [other_id]


def test_lists_members_a_page_at_a_time(client: TestClient, sign_in: SignIn) -> None:
    _, admin = sign_in("admin", Role.ADMIN)
    _, member = sign_in("member")
    group_id = _create_group(client, admin, "Guides")
    for name in ("carla", "ana", "bea"):
        sign_in(name)
        client.post(
            f"/groups/{group_id}/members", json={"email": f"{name}@example.com"}, headers=admin
        )
    url = f"/groups/{group_id}/members/page"

    first = client.get(url, params={"limit": 2}, headers=admin)
    assert first.status_code == 200, first.text
    # Sorted by email.
    assert [m["email"] for m in first.json()["data"]] == ["ana@example.com", "bea@example.com"]
    cursor = first.json()["pagination"]["nextCursor"]
    rest = client.get(url, params={"limit": 2, "cursor": cursor}, headers=admin).json()
    assert [m["email"] for m in rest["data"]] == ["carla@example.com"]
    assert rest["pagination"]["total"] == 3

    # Only those who manage the group see who's in it.
    assert client.get(url, headers=member).status_code == 403
