import collections.abc
import dataclasses

from app.auth.application.ports.google_oauth import GoogleOAuthClient
from app.auth.application.ports.unit_of_work import AuthUnitOfWork
from app.auth.application.service import AuthService, TokenPair
from app.auth.domain.exceptions import UnverifiedEmailError
from app.auth.domain.user import User, normalize_email


@dataclasses.dataclass(frozen=True, slots=True)
class GoogleLoginService:
    """Signing in with Google: the first sign-in creates the account, or links it to an existing
    one with the same (verified) email."""

    # The Google HTTP calls run outside `async with self.uow()` so they don't hold a database
    # connection.
    uow: collections.abc.Callable[[], AuthUnitOfWork]
    google: GoogleOAuthClient
    sessions: AuthService

    def authorization_url(self, state: str) -> str:
        return self.google.authorization_url(state)

    async def login(self, code: str) -> TokenPair:
        identity = await self.google.fetch_identity(code)
        if not identity.email_verified:
            raise UnverifiedEmailError()

        async with self.uow() as uow:
            user = await uow.users.get_by_google_subject(identity.subject)

            if user is None:
                email = normalize_email(identity.email)
                user = await uow.users.get_by_email(email)

                if user is None:
                    user = await uow.users.add(
                        User(
                            email=email,
                            full_name=identity.full_name,
                            google_subject=identity.subject,
                        )
                    )
                else:
                    user.link_google_account(identity.subject)
                    user = await uow.users.update(user)

        return await self.sessions.sign_in(user)
