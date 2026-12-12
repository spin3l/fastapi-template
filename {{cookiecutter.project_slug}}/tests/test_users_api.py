from fastapi.testclient import TestClient

from app.auth.domain.roles import Role
from tests.fakes.auth import SignIn


def test_admin_sets_role(client: TestClient, sign_in: SignIn) -> None:
    _, admin = sign_in("admin", Role.ADMIN)
    ada_id, _ = sign_in("ada")

    response = client.patch(f"/users/{ada_id}/role", json={"role": "user_admin"}, headers=admin)

    assert response.status_code == 200, response.text
    assert response.json()["role"] == "user_admin"


def test_non_admin_cannot_set_role(client: TestClient, sign_in: SignIn) -> None:
    ada_id, ada = sign_in("ada", Role.USER_ADMIN)

    response = client.patch(f"/users/{ada_id}/role", json={"role": "admin"}, headers=ada)

    assert response.status_code == 403
    assert response.json() == {"detail": "Not enough permissions", "code": "forbidden"}


def test_invalid_role_is_rejected(client: TestClient, sign_in: SignIn) -> None:
    _, admin = sign_in("admin", Role.ADMIN)
    ada_id, _ = sign_in("ada")

    response = client.patch(f"/users/{ada_id}/role", json={"role": "root"}, headers=admin)

    assert response.status_code == 422


def test_grant_lifecycle(client: TestClient, sign_in: SignIn) -> None:
    _, admin = sign_in("admin", Role.ADMIN)
    ua_id, _ = sign_in("ua", Role.USER_ADMIN)
    grant = {"resourceType": "group", "resourceId": "7"}

    assert client.post(f"/users/{ua_id}/grants", json=grant, headers=admin).status_code == 201
    assert client.get(f"/users/{ua_id}/grants", headers=admin).json() == [grant]

    url = f"/users/{ua_id}/grants/group/7"
    assert client.delete(url, headers=admin).status_code == 204
    assert client.get(f"/users/{ua_id}/grants", headers=admin).json() == []
