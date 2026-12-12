import dataclasses
import datetime
import typing

import jwt
import pydantic

from app.auth.application.ports.token_service import TokenService, TokenSubject
from app.auth.domain.exceptions import InvalidTokenError

ACCESS = "access"
REFRESH = "refresh"


@dataclasses.dataclass(frozen=True, slots=True)
class JwtTokenService(TokenService):
    secret: pydantic.SecretStr
    algorithm: str
    ttl_minutes: int
    refresh_ttl_minutes: int
    issuer: str = "{{ cookiecutter.project_slug }}"

    @typing.override
    def issue(self, user_id: int, version: int = 0) -> str:
        return self._issue(user_id, version, ACCESS, self.ttl_minutes)

    @typing.override
    def verify(self, token: str) -> TokenSubject:
        return self._verify(token, ACCESS)

    @typing.override
    def issue_refresh(self, user_id: int, version: int = 0) -> str:
        return self._issue(user_id, version, REFRESH, self.refresh_ttl_minutes)

    @typing.override
    def verify_refresh(self, token: str) -> TokenSubject:
        return self._verify(token, REFRESH)

    def _issue(self, user_id: int, version: int, kind: str, ttl_minutes: int) -> str:
        now = datetime.datetime.now(datetime.UTC)
        claims = {
            "sub": str(user_id),
            "ver": version,
            "iss": self.issuer,
            "typ": kind,
            "iat": now,
            "exp": now + datetime.timedelta(minutes=ttl_minutes),
        }
        return jwt.encode(claims, self.secret.get_secret_value(), algorithm=self.algorithm)

    def _verify(self, token: str, kind: str) -> TokenSubject:
        try:
            claims = jwt.decode(
                token,
                self.secret.get_secret_value(),
                algorithms=[self.algorithm],
                issuer=self.issuer,
                options={"require": ["sub", "iss", "typ", "iat", "exp"]},
            )
            # A refresh token must never pass as an access token, nor the reverse.
            if claims["typ"] != kind:
                raise InvalidTokenError()
            # Tokens from before versions count as version 0, which every user starts at.
            return TokenSubject(user_id=int(claims["sub"]), version=int(claims.get("ver", 0)))
        except (jwt.PyJWTError, ValueError, TypeError) as exc:
            raise InvalidTokenError() from exc
