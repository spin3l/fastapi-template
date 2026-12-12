import dataclasses
import typing

from sqlalchemy.ext.asyncio import AsyncSession

from app.groups.application.ports.group_repository import GroupRepository
from app.groups.application.ports.unit_of_work import GroupsUnitOfWork
from app.groups.infrastructure.persistence.sqlalchemy_repository import SqlAlchemyGroupRepository
from app.shared.infrastructure.persistence.unit_of_work import SqlAlchemyUnitOfWork


@dataclasses.dataclass(slots=True)
class SqlAlchemyGroupsUnitOfWork(SqlAlchemyUnitOfWork, GroupsUnitOfWork):
    groups: GroupRepository = dataclasses.field(init=False)

    @typing.override
    def _bind(self, session: AsyncSession) -> None:
        self.groups = SqlAlchemyGroupRepository(session=session)
