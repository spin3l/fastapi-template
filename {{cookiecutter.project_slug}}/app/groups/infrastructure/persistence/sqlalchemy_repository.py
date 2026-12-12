import collections
import collections.abc
import dataclasses
import typing

from sqlalchemy import select

from app.groups.application.ports.group_repository import GroupRepository
from app.groups.domain.exceptions import GroupNameTakenError, RoleNameTakenError
from app.groups.domain.group import Group, GroupRole, Membership
from app.groups.infrastructure.persistence.orm import (
    GroupMemberModel,
    GroupModel,
    GroupRoleModel,
)
from app.shared.infrastructure.persistence.repository import GenericRepository


@dataclasses.dataclass(frozen=True, slots=True)
class SqlAlchemyGroupRepository(GenericRepository[Group, GroupModel], GroupRepository):
    """Runs inside a `SqlAlchemyGroupsUnitOfWork` session; it flushes but never commits.

    Groups carry their members and roles, so it reads them itself rather than via `to_domain`."""

    model: type[GroupModel] = GroupModel
    integrity_error = GroupNameTakenError

    @typing.override
    async def list_groups(self, group_ids: collections.abc.Collection[int] | None) -> list[Group]:
        statement = select(GroupModel).order_by(GroupModel.name)
        if group_ids is not None:
            statement = statement.where(GroupModel.id.in_(group_ids))

        models = list(await self.session.scalars(statement))
        ids = [model.id for model in models]
        members = await self._members(ids)
        roles = await self._roles(ids)
        return [
            Group(
                id=model.id,
                name=model.name,
                members=members.get(model.id, []),
                roles=roles.get(model.id, []),
            )
            for model in models
        ]

    @typing.override
    async def get(self, group_id: int) -> Group | None:
        model = await self.session.get(GroupModel, group_id)
        if model is None:
            return None
        members = await self._members([group_id])
        roles = await self._roles([group_id])
        return Group(
            id=model.id,
            name=model.name,
            members=members.get(group_id, []),
            roles=roles.get(group_id, []),
        )

    @typing.override
    async def add(self, name: str) -> Group:
        model = GroupModel(name=name)
        self.session.add(model)
        await self.flush()
        return Group(id=model.id, name=model.name)

    @typing.override
    async def rename(self, group_id: int, name: str) -> None:
        model = await self.session.get_one(GroupModel, group_id)
        model.name = name
        await self.flush()

    @typing.override
    async def delete(self, group_id: int) -> None:
        # Memberships, roles and the group's content go with it (ON DELETE CASCADE).
        if (model := await self.session.get(GroupModel, group_id)) is not None:
            await self.session.delete(model)
            await self.session.flush()

    @typing.override
    async def get_membership(self, group_id: int, user_id: int) -> Membership | None:
        model = await self.session.get(GroupMemberModel, (group_id, user_id))
        return None if model is None else self._membership(model)

    @typing.override
    async def group_ids_of_member(self, user_id: int) -> list[int]:
        ids = await self.session.scalars(
            select(GroupMemberModel.group_id).where(GroupMemberModel.user_id == user_id),
        )
        return list(ids)

    @typing.override
    async def add_member(self, group_id: int, user_id: int) -> None:
        if await self.session.get(GroupMemberModel, (group_id, user_id)) is None:
            self.session.add(GroupMemberModel(group_id=group_id, user_id=user_id))
            await self.session.flush()

    @typing.override
    async def remove_member(self, group_id: int, user_id: int) -> None:
        if (model := await self.session.get(GroupMemberModel, (group_id, user_id))) is not None:
            await self.session.delete(model)
            await self.session.flush()

    @typing.override
    async def set_member_permissions(
        self,
        group_id: int,
        user_id: int,
        permissions: tuple[str, ...],
    ) -> None:
        if (model := await self.session.get(GroupMemberModel, (group_id, user_id))) is not None:
            model.permissions = list(permissions)
            await self.session.flush()

    @typing.override
    async def set_member_role(self, group_id: int, user_id: int, role_id: int | None) -> None:
        if (model := await self.session.get(GroupMemberModel, (group_id, user_id))) is not None:
            model.role_id = role_id
            await self.session.flush()

    @typing.override
    async def add_role(self, group_id: int, name: str, permissions: tuple[str, ...]) -> GroupRole:
        model = GroupRoleModel(group_id=group_id, name=name, permissions=list(permissions))
        self.session.add(model)
        await self._flush_role()
        return self._role(model)

    @typing.override
    async def update_role(
        self,
        role_id: int,
        name: str,
        permissions: tuple[str, ...],
    ) -> GroupRole:
        model = await self.session.get_one(GroupRoleModel, role_id)
        model.name = name
        model.permissions = list(permissions)
        await self._flush_role()
        return self._role(model)

    @typing.override
    async def delete_role(self, role_id: int) -> None:
        # Members who had it keep their membership (ON DELETE SET NULL).
        if (model := await self.session.get(GroupRoleModel, role_id)) is not None:
            await self.session.delete(model)
            await self.session.flush()

    async def _flush_role(self) -> None:
        await self.flush(RoleNameTakenError)

    async def _roles(self, group_ids: list[int]) -> dict[int, list[GroupRole]]:
        if not group_ids:
            return {}
        models = await self.session.scalars(
            select(GroupRoleModel)
            .where(GroupRoleModel.group_id.in_(group_ids))
            .order_by(GroupRoleModel.name),
        )
        roles: dict[int, list[GroupRole]] = collections.defaultdict(list)
        for model in models:
            roles[model.group_id].append(self._role(model))
        return roles

    async def _members(self, group_ids: list[int]) -> dict[int, list[Membership]]:
        if not group_ids:
            return {}
        models = await self.session.scalars(
            select(GroupMemberModel)
            .where(GroupMemberModel.group_id.in_(group_ids))
            .order_by(GroupMemberModel.user_id),
        )
        members: dict[int, list[Membership]] = collections.defaultdict(list)
        for model in models:
            members[model.group_id].append(self._membership(model))
        return members

    @staticmethod
    def _role(model: GroupRoleModel) -> GroupRole:
        return GroupRole(
            id=model.id,
            name=model.name,
            permissions=tuple(sorted(model.permissions)),
        )

    @staticmethod
    def _membership(model: GroupMemberModel) -> Membership:
        return Membership(
            user_id=model.user_id,
            permissions=tuple(sorted(model.permissions)),
            role_id=model.role_id,
        )
