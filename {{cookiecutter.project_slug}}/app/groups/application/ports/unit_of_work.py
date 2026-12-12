import typing

from app.shared.application.ports import UnitOfWork

from .group_repository import GroupRepository


class GroupsUnitOfWork(UnitOfWork, typing.Protocol):
    groups: GroupRepository
