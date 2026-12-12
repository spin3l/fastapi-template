import collections.abc
import dataclasses
import datetime

from app.auth.application.ports.token_service import TokenService, TokenSubject
from app.auth.application.ports.unit_of_work import AuthUnitOfWork
from app.auth.domain.exceptions import InvalidTokenError
from app.auth.domain.user import User


def utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


@dataclasses.dataclass(frozen=True, slots=True)
class TokenPair:
    access: str
    refresh: str


@dataclasses.dataclass(frozen=True, slots=True)
class AuthService:
    """Sessions, whichever way the user signed in: tokens, refresh and logout.

    Each sign-in method (its own service) proves who the user is, then calls `sign_in`.
    """

    uow: collections.abc.Callable[[], AuthUnitOfWork]
    tokens: TokenService
    clock: collections.abc.Callable[[], datetime.datetime] = utc_now

    async def sign_in(self, user: User) -> TokenPair:
        """Tokens for a user who just proved who they are; records when they signed in."""
        user.ensure_can_login()
        async with self.uow() as uow:
            user.record_login(self.clock())
            user = await uow.users.update(user)
        return self._issue_tokens(user)

    async def authenticate(self, token: str) -> User:
        user = await self._holder(self.tokens.verify(token))
        user.ensure_can_login()
        return user

    async def refresh(self, refresh_token: str) -> TokenPair:
        """New tokens for a still-valid refresh token, as long as the user may still log in."""
        return self._issue_tokens(await self._holder(self.tokens.verify_refresh(refresh_token)))

    async def logout(self, refresh_token: str | None) -> None:
        """Revokes every token of the refresh token's user, on every device: a stolen one stops
        working too. A missing or invalid token has nothing to revoke."""
        if refresh_token is None:
            return
        try:
            subject = self.tokens.verify_refresh(refresh_token)
        except InvalidTokenError:
            return
        async with self.uow() as uow:
            user = await uow.users.get_by_id(subject.user_id)
            if user is None or user.token_version != subject.version:
                return
            user.revoke_tokens()
            await uow.users.update(user)

    async def _holder(self, subject: TokenSubject) -> User:
        """The user a token was issued to, unless their tokens were revoked since."""
        async with self.uow() as uow:
            user = await uow.users.get_by_id(subject.user_id)
        if user is None or user.token_version != subject.version:
            raise InvalidTokenError()
        return user

    def _issue_tokens(self, user: User) -> TokenPair:
        user.ensure_can_login()
        if user.id is None:
            raise ValueError("Cannot issue a token for a user that hasn't been persisted")

        return TokenPair(
            access=self.tokens.issue(user.id, user.token_version),
            refresh=self.tokens.issue_refresh(user.id, user.token_version),
        )
