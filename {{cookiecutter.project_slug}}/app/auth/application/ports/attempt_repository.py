import datetime
import typing


class AttemptRepository(typing.Protocol):
    """Timestamps of attempts (failed logins, sign-ups) by key, for rate limits that hold across
    every server instance."""

    async def count_since(self, key: str, since: datetime.datetime) -> int: ...

    async def add(self, key: str, at: datetime.datetime) -> None: ...

    async def clear(self, key: str) -> None:
        """Forgets the key's attempts, e.g. after a successful login."""
        ...

    async def prune(self, before: datetime.datetime) -> None:
        """Forgets every attempt older than `before`: no limit looks that far back."""
        ...
