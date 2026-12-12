import dataclasses
import datetime
import typing

from app.auth.application.ports.attempt_repository import AttemptRepository
from app.auth.infrastructure.persistence.orm import AttemptModel
from app.shared.infrastructure.persistence.repository import GenericRepository


@dataclasses.dataclass(frozen=True, slots=True)
class SqlAlchemyAttemptRepository(GenericRepository[None, AttemptModel], AttemptRepository):
    """Runs inside a `SqlAlchemyUnitOfWork` session; it flushes but never commits."""

    model: type[AttemptModel] = AttemptModel

    @typing.override
    async def count_since(self, key: str, since: datetime.datetime) -> int:
        return await self.count(AttemptModel.at >= since, key=key)

    @typing.override
    async def add(self, key: str, at: datetime.datetime) -> None:
        self.session.add(AttemptModel(key=key, at=at))
        await self.flush()

    @typing.override
    async def clear(self, key: str) -> None:
        await self.destroy_where(key=key)

    @typing.override
    async def prune(self, before: datetime.datetime) -> None:
        await self.destroy_where(AttemptModel.at < before)
