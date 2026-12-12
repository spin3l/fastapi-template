import dataclasses
import typing
import urllib.parse

import anyio.to_thread
import httpx
import jwt
import pydantic

from app.auth.application.ports.google_oauth import GoogleIdentity, GoogleOAuthClient
from app.auth.domain.exceptions import IdentityProviderError


async def create_http_client(timeout_seconds: float) -> typing.AsyncIterator[httpx.AsyncClient]:
    async with httpx.AsyncClient(timeout=timeout_seconds) as client:
        yield client


@dataclasses.dataclass(frozen=True, slots=True)
class GoogleOAuthHttpClient(GoogleOAuthClient):
    http: httpx.AsyncClient
    client_id: str
    client_secret: pydantic.SecretStr
    redirect_uri: str
    authorization_endpoint: str
    token_url: str
    jwks_url: str
    # The `iss` an ID token may carry.
    issuers: list[str]
    jwks: jwt.PyJWKClient = dataclasses.field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "jwks", jwt.PyJWKClient(self.jwks_url))

    @typing.override
    def authorization_url(self, state: str) -> str:
        params = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "prompt": "select_account",
        }
        return f"{self.authorization_endpoint}?{urllib.parse.urlencode(params)}"

    @typing.override
    async def fetch_identity(self, code: str) -> GoogleIdentity:
        try:
            response = await self.http.post(
                self.token_url,
                data={
                    "code": code,
                    "client_id": self.client_id,
                    "client_secret": self.client_secret.get_secret_value(),
                    "redirect_uri": self.redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            response.raise_for_status()
            id_token: str = response.json()["id_token"]

            # PyJWKClient fetches and caches Google's keys with blocking I/O.
            signing_key = await anyio.to_thread.run_sync(
                self.jwks.get_signing_key_from_jwt, id_token
            )
            claims = jwt.decode(
                id_token,
                signing_key.key,
                algorithms=["RS256"],
                audience=self.client_id,
                issuer=self.issuers,
                options={"require": ["sub", "email", "iss", "aud", "exp"]},
            )
        except (httpx.HTTPError, KeyError, jwt.PyJWTError) as exc:
            raise IdentityProviderError() from exc

        return GoogleIdentity(
            subject=claims["sub"],
            email=claims["email"],
            email_verified=bool(claims.get("email_verified", False)),
            full_name=claims.get("name", "")[:64],
        )
