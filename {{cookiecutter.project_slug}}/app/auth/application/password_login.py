import collections.abc
import dataclasses
import datetime

from app.auth.application.ports.password_hasher import PasswordHasher
from app.auth.application.ports.unit_of_work import AuthUnitOfWork
from app.auth.application.service import AuthService, TokenPair, utc_now
from app.auth.domain.exceptions import (
    EmailAlreadyRegisteredError,
    InvalidCredentialsError,
    TooManyAttemptsError,
)
from app.auth.domain.user import User, normalize_email

# Sign-ups are limited app-wide, under this one key: behind a proxy or CDN the API has no client
# address it could trust.
SIGNUP_KEY = "signup"


def _login_key(email: str) -> str:
    return f"login:{email}"


@dataclasses.dataclass(frozen=True, slots=True)
class PasswordLoginService:
    """Signing up and in with an email and a password."""

    # Slow work (hashing) runs outside `async with self.uow()` so it doesn't hold a database
    # connection.
    uow: collections.abc.Callable[[], AuthUnitOfWork]
    password_hasher: PasswordHasher
    sessions: AuthService
    # Password guessing: an email takes `login_limit` failed logins per window, then waits it out.
    login_limit: int
    login_window: datetime.timedelta
    # Mass sign-ups (and probing which emails are registered): this many per window, app-wide.
    signup_limit: int
    signup_window: datetime.timedelta
    clock: collections.abc.Callable[[], datetime.datetime] = utc_now

    async def register(self, email: str, full_name: str, password: str) -> User:
        email = normalize_email(email)
        # Counted before the email is checked (in its own transaction, kept even if the sign-up
        # fails), so probing registered emails uses the allowance up too.
        await self._attempt(SIGNUP_KEY, self.signup_limit, self.signup_window)
        hashed_password = await self.password_hasher.hash(password)

        async with self.uow() as uow:
            if await uow.users.get_by_email(email) is not None:
                raise EmailAlreadyRegisteredError()

            return await uow.users.add(
                User(
                    email=email,
                    full_name=full_name,
                    hashed_password=hashed_password,
                )
            )

    async def login(self, email: str, password: str) -> TokenPair:
        """Limited per email, registered or not (so the limit reveals nothing): after
        `login_limit` failures in `login_window`, even the right password waits."""
        email = normalize_email(email)
        key = _login_key(email)
        async with self.uow() as uow:
            since = self.clock() - self.login_window
            if await uow.attempts.count_since(key, since) >= self.login_limit:
                raise TooManyAttemptsError(self.login_window)
            user = await uow.users.get_by_email(email)

        if user is None or user.hashed_password is None:
            # Spend the same time as a real check so response timing doesn't reveal
            # which emails are registered.
            await self.password_hasher.hash(password)
            await self._record(key)
            raise InvalidCredentialsError()

        if not await self.password_hasher.verify(password, user.hashed_password):
            await self._record(key)
            raise InvalidCredentialsError()

        async with self.uow() as uow:
            await uow.attempts.clear(key)
        return await self.sessions.sign_in(user)

    async def _attempt(self, key: str, limit: int, window: datetime.timedelta) -> None:
        """Counts one attempt, or raises `TooManyAttemptsError` when `limit` are in `window`."""
        now = self.clock()
        async with self.uow() as uow:
            if await uow.attempts.count_since(key, now - window) >= limit:
                raise TooManyAttemptsError(window)
            await uow.attempts.add(key, now)
            await uow.attempts.prune(now - self._keep_attempts)

    async def _record(self, key: str) -> None:
        """Counts one failed attempt, in its own transaction: the error that follows rolls
        nothing back."""
        now = self.clock()
        async with self.uow() as uow:
            await uow.attempts.add(key, now)
            await uow.attempts.prune(now - self._keep_attempts)

    @property
    def _keep_attempts(self) -> datetime.timedelta:
        """Attempts older than every window are deleted as new ones come in."""
        return max(self.login_window, self.signup_window)
