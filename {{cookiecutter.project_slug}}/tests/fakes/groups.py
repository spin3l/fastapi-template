import collections.abc
import dataclasses
import datetime
import itertools
import typing

from app.groups.application.ports.group_repository import GroupRepository
from app.groups.application.ports.group_scoped_repository import GroupScopedRepository
from app.groups.application.ports.unit_of_work import GroupsUnitOfWork
from app.groups.domain.exceptions import GroupNameTakenError, RoleNameTakenError
from app.groups.domain.group import Group, GroupRole, Membership
from app.groups.domain.group_owned import GroupOwned
from app.shared.domain.pagination import Page, PageRequest, paginate_list
from tests.fakes.shared import InMemoryUnitOfWork


@dataclasses.dataclass
class InMemoryGroupRepository(GroupRepository):
    groups: dict[int, str] = dataclasses.field(default_factory=dict)
    # (group_id, user_id) -> permissions
    members: dict[tuple[int, int], tuple[str, ...]] = dataclasses.field(default_factory=dict)
    # (group_id, user_id) -> role id, for members who have one
    member_roles: dict[tuple[int, int], int] = dataclasses.field(default_factory=dict)
    # role id -> (group_id, role)
    roles: dict[int, tuple[int, GroupRole]] = dataclasses.field(default_factory=dict)
    _ids: "itertools.count[int]" = dataclasses.field(default_factory=lambda: itertools.count(1))

    @typing.override
    async def list_groups(self, group_ids: collections.abc.Collection[int] | None) -> list[Group]:
        ids = [i for i in self.groups if group_ids is None or i in group_ids]
        return sorted((self._group(i) for i in ids), key=lambda g: g.name)

    @typing.override
    async def get(self, group_id: int) -> Group | None:
        return self._group(group_id) if group_id in self.groups else None

    @typing.override
    async def add(self, name: str) -> Group:
        if name in self.groups.values():
            raise GroupNameTakenError()
        group_id = next(self._ids)
        self.groups[group_id] = name
        return self._group(group_id)

    @typing.override
    async def rename(self, group_id: int, name: str) -> None:
        if any(n == name and i != group_id for i, n in self.groups.items()):
            raise GroupNameTakenError()
        self.groups[group_id] = name

    @typing.override
    async def delete(self, group_id: int) -> None:
        self.groups.pop(group_id, None)
        self.members = {key: p for key, p in self.members.items() if key[0] != group_id}
        self.member_roles = {k: r for k, r in self.member_roles.items() if k[0] != group_id}
        self.roles = {i: (g, role) for i, (g, role) in self.roles.items() if g != group_id}

    @typing.override
    async def get_membership(self, group_id: int, user_id: int) -> Membership | None:
        if (group_id, user_id) not in self.members:
            return None
        return self._membership(group_id, user_id)

    @typing.override
    async def group_ids_of_member(self, user_id: int) -> list[int]:
        return [g for g, u in self.members if u == user_id]

    @typing.override
    async def set_member_permissions(
        self,
        group_id: int,
        user_id: int,
        permissions: tuple[str, ...],
    ) -> None:
        if (group_id, user_id) in self.members:
            self.members[(group_id, user_id)] = permissions

    @typing.override
    async def add_member(self, group_id: int, user_id: int) -> None:
        self.members.setdefault((group_id, user_id), ())

    @typing.override
    async def remove_member(self, group_id: int, user_id: int) -> None:
        self.members.pop((group_id, user_id), None)
        self.member_roles.pop((group_id, user_id), None)

    @typing.override
    async def set_member_role(self, group_id: int, user_id: int, role_id: int | None) -> None:
        if (group_id, user_id) not in self.members:
            return
        if role_id is None:
            self.member_roles.pop((group_id, user_id), None)
        else:
            self.member_roles[(group_id, user_id)] = role_id

    @typing.override
    async def add_role(self, group_id: int, name: str, permissions: tuple[str, ...]) -> GroupRole:
        self._ensure_role_name_free(group_id, name, None)
        role = GroupRole(id=next(self._ids), name=name, permissions=permissions)
        self.roles[role.id] = (group_id, role)
        return role

    @typing.override
    async def update_role(
        self,
        role_id: int,
        name: str,
        permissions: tuple[str, ...],
    ) -> GroupRole:
        group_id, _ = self.roles[role_id]
        self._ensure_role_name_free(group_id, name, role_id)
        role = GroupRole(id=role_id, name=name, permissions=permissions)
        self.roles[role_id] = (group_id, role)
        return role

    @typing.override
    async def delete_role(self, role_id: int) -> None:
        self.roles.pop(role_id, None)
        self.member_roles = {k: r for k, r in self.member_roles.items() if r != role_id}

    def _ensure_role_name_free(self, group_id: int, name: str, role_id: int | None) -> None:
        if any(
            g == group_id and r.name == name and i != role_id for i, (g, r) in self.roles.items()
        ):
            raise RoleNameTakenError()

    def _membership(self, group_id: int, user_id: int) -> Membership:
        return Membership(
            user_id=user_id,
            permissions=self.members[(group_id, user_id)],
            role_id=self.member_roles.get((group_id, user_id)),
        )

    def _group(self, group_id: int) -> Group:
        members = [self._membership(g, u) for g, u in self.members if g == group_id]
        return Group(
            id=group_id,
            name=self.groups[group_id],
            members=sorted(members, key=lambda m: m.user_id),
            roles=sorted(
                (r for g, r in self.roles.values() if g == group_id), key=lambda r: r.name
            ),
        )


@dataclasses.dataclass
class FakeGroupsUnitOfWork(InMemoryUnitOfWork, GroupsUnitOfWork):
    groups: InMemoryGroupRepository = dataclasses.field(default_factory=InMemoryGroupRepository)


@dataclasses.dataclass
class InMemoryGroupScopedRepository[E: GroupOwned](GroupScopedRepository[E]):
    rows: dict[int, E] = dataclasses.field(default_factory=dict)
    _ids: "itertools.count[int]" = dataclasses.field(default_factory=lambda: itertools.count(1))

    @typing.override
    async def list_for_group(self, group_id: int) -> list[E]:
        return [
            dataclasses.replace(e) for _, e in sorted(self.rows.items()) if e.group_id == group_id
        ]

    @typing.override
    async def list_page(self, group_id: int, page: PageRequest) -> Page[E]:
        return await paginate_list(await self.list_for_group(group_id), page, lambda e: (e.id,))

    @typing.override
    async def get(self, group_id: int, entity_id: int) -> E | None:
        entity = self.rows.get(entity_id)
        return dataclasses.replace(entity) if entity and entity.group_id == group_id else None

    @typing.override
    async def add(self, entity: E) -> E:
        now = datetime.datetime.now(datetime.UTC)
        stored = dataclasses.replace(entity, id=next(self._ids), created_at=now, updated_at=now)
        assert stored.id is not None
        self.rows[stored.id] = stored
        return dataclasses.replace(stored)

    @typing.override
    async def update(self, entity: E) -> E:
        assert entity.id is not None
        old = self.rows[entity.id]
        stored = dataclasses.replace(
            entity,
            group_id=old.group_id,
            created_by=old.created_by,
            created_at=old.created_at,
            updated_at=datetime.datetime.now(datetime.UTC),
        )
        self.rows[entity.id] = stored
        return dataclasses.replace(stored)

    @typing.override
    async def delete(self, group_id: int, entity_id: int) -> None:
        if (entity := self.rows.get(entity_id)) is not None and entity.group_id == group_id:
            del self.rows[entity_id]

    @typing.override
    async def existing_ids(
        self,
        group_id: int,
        entity_ids: collections.abc.Collection[int],
    ) -> set[int]:
        return {i for i in entity_ids if i in self.rows and self.rows[i].group_id == group_id}
