import dataclasses
import typing


@dataclasses.dataclass(frozen=True, slots=True)
class TokenSubject:
    """Who a token was issued to, and at which of their token versions. Bumping a user's
    `token_version` (at logout) makes every token issued before it invalid."""

    user_id: int
    version: int = 0


class TokenService(typing.Protocol):
    def issue(self, user_id: int, version: int = 0) -> str:
        """A short-lived access token, sent as `Authorization: Bearer`."""
        ...

    def verify(self, token: str) -> TokenSubject:
        """Who an access token was issued to, or raise `InvalidTokenError`."""
        ...

    def issue_refresh(self, user_id: int, version: int = 0) -> str:
        """A long-lived token that only buys new access tokens."""
        ...

    def verify_refresh(self, token: str) -> TokenSubject:
        """Who a refresh token was issued to, or raise `InvalidTokenError`."""
        ...
