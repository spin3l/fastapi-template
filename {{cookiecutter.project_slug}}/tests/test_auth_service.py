import pytest

from app.auth.application.service import AuthService
from app.auth.domain.exceptions import InactiveUserError, InvalidTokenError
from app.auth.domain.user import User
from tests.fakes.auth import InMemoryUserRepository

pytestmark = pytest.mark.anyio


async def _user(users: InMemoryUserRepository) -> User:
    return await users.add(User(email="ada@example.com", full_name="Ada"))


async def test_sign_in_records_when_it_happened(
    auth_service: AuthService,
    users: InMemoryUserRepository,
) -> None:
    user = await _user(users)
    assert user.last_login_at is None

    tokens = await auth_service.sign_in(user)

    assert (await auth_service.authenticate(tokens.access)).last_login_at is not None


async def test_sign_in_refuses_inactive_users(
    auth_service: AuthService,
    users: InMemoryUserRepository,
) -> None:
    user = await _user(users)
    user.is_active = False

    with pytest.raises(InactiveUserError):
        await auth_service.sign_in(user)
    assert user.last_login_at is None


async def test_authenticate_rejects_token_for_deleted_user(
    auth_service: AuthService,
    users: InMemoryUserRepository,
) -> None:
    tokens = await auth_service.sign_in(await _user(users))
    users.users.clear()

    with pytest.raises(InvalidTokenError):
        await auth_service.authenticate(tokens.access)


async def test_refresh_issues_new_tokens(
    auth_service: AuthService,
    users: InMemoryUserRepository,
) -> None:
    user = await _user(users)
    tokens = await auth_service.sign_in(user)

    fresh = await auth_service.refresh(tokens.refresh)

    assert (await auth_service.authenticate(fresh.access)).id == user.id


async def test_logout_revokes_every_token_of_the_user(
    auth_service: AuthService,
    users: InMemoryUserRepository,
) -> None:
    user = await _user(users)
    first = await auth_service.sign_in(user)
    second = await auth_service.sign_in(user)

    await auth_service.logout(first.refresh)

    for tokens in (first, second):
        with pytest.raises(InvalidTokenError):
            await auth_service.authenticate(tokens.access)
        with pytest.raises(InvalidTokenError):
            await auth_service.refresh(tokens.refresh)


async def test_logout_ignores_missing_or_bad_tokens(auth_service: AuthService) -> None:
    await auth_service.logout(None)
    await auth_service.logout("garbage")
