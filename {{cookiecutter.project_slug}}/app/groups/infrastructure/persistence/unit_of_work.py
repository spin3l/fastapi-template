import dataclasses
import typing

from sqlalchemy.ext.asyncio import AsyncSession

from app.groups.application.ports import GroupRepository, GroupsUnitOfWork
from app.shared.infrastructure.persistence import SqlAlchemyUnitOfWork

from .sqlalchemy_repository import SqlAlchemyGroupRepository


@dataclasses.dataclass(slots=True)
class SqlAlchemyGroupsUnitOfWork(SqlAlchemyUnitOfWork, GroupsUnitOfWork):
    groups: GroupRepository = dataclasses.field(init=False)

    @typing.override
    def _bind(self, session: AsyncSession) -> None:
        self.groups = SqlAlchemyGroupRepository(session=session)
