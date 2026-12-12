import typing

from app.groups.application.ports.group_repository import GroupRepository
from app.shared.application.ports.unit_of_work import UnitOfWork


class GroupsUnitOfWork(UnitOfWork, typing.Protocol):
    groups: GroupRepository
