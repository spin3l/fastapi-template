import dataclasses

import pydantic
import pytest

from app.auth.application.ports.token_service import TokenSubject
from app.auth.domain.exceptions import InvalidTokenError
from app.auth.infrastructure.security.jwt_token_service import JwtTokenService


def test_issued_token_round_trips(token_service: JwtTokenService) -> None:
    assert token_service.verify(token_service.issue(42)) == TokenSubject(42, 0)
    assert token_service.verify(token_service.issue(42, 3)) == TokenSubject(42, 3)


def test_expired_token_is_rejected(token_service: JwtTokenService) -> None:
    expired = dataclasses.replace(token_service, ttl_minutes=-1)

    with pytest.raises(InvalidTokenError):
        token_service.verify(expired.issue(42))


def test_token_signed_with_other_secret_is_rejected(token_service: JwtTokenService) -> None:
    other = dataclasses.replace(
        token_service, secret=pydantic.SecretStr("another-secret-that-is-32-bytes-long!")
    )

    with pytest.raises(InvalidTokenError):
        token_service.verify(other.issue(42))


def test_garbage_token_is_rejected(token_service: JwtTokenService) -> None:
    with pytest.raises(InvalidTokenError):
        token_service.verify("not-a-jwt")


def test_refresh_token_round_trips(token_service: JwtTokenService) -> None:
    assert token_service.verify_refresh(token_service.issue_refresh(42, 2)) == TokenSubject(42, 2)


def test_refresh_token_is_not_an_access_token(token_service: JwtTokenService) -> None:
    with pytest.raises(InvalidTokenError):
        token_service.verify(token_service.issue_refresh(42))


def test_access_token_is_not_a_refresh_token(token_service: JwtTokenService) -> None:
    with pytest.raises(InvalidTokenError):
        token_service.verify_refresh(token_service.issue(42))
