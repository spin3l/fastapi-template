import collections.abc
import dataclasses

from app.auth.domain.exceptions import ForbiddenError
from app.auth.domain.user import User, normalize_email
from app.groups.application.ports.resource_access import ResourceAccess
from app.groups.application.ports.unit_of_work import GroupsUnitOfWork
from app.groups.application.ports.user_directory import UserDirectory
from app.groups.domain.exceptions import (
    GroupNotFoundError,
    InvalidGroupNameError,
    InvalidRoleNameError,
    NotAMemberError,
    UnknownMemberError,
    UnknownPermissionError,
)
from app.groups.domain.group import (
    Group,
    GroupDetails,
    GroupRole,
    Member,
    MyGroup,
    normalize_group_name,
)
from app.shared.domain.pagination import Page, PageRequest, paginate_list


@dataclasses.dataclass(frozen=True, slots=True)
class GroupService:
    """Group use cases. Those that take an `actor` check it themselves (via `ResourceAccess`);
    the rest are guarded by the routes (`require_resource_access`)."""

    uow: collections.abc.Callable[[], GroupsUnitOfWork]
    users: UserDirectory
    access: ResourceAccess
    # What a member may be given, e.g. "orders.write"; the modules that check them define them.
    known_permissions: frozenset[str]

    async def list_groups(self, actor: User) -> list[GroupDetails]:
        """Admins see every group; user admins only the groups granted to them."""
        managed = await self.access.managed_group_ids(actor)
        async with self.uow() as uow:
            groups = await uow.groups.list_groups(managed)
        return await self._details(groups)

    async def groups_for_user(self, actor: User) -> list[MyGroup]:
        """Groups the user belongs to or manages, with what they may do in each."""
        assert actor.id is not None
        try:
            managed = await self.access.managed_group_ids(actor)
        except ForbiddenError:
            managed = set()  # Plain users manage nothing; they only see their memberships.

        async with self.uow() as uow:
            member_of = set(await uow.groups.group_ids_of_member(actor.id))
            groups = await uow.groups.list_groups(None if managed is None else member_of | managed)

        return [
            MyGroup(
                id=group.id,
                name=group.name,
                can_manage=managed is None or group.id in managed,
                permissions=group.permissions_of(actor.id) or (),
            )
            for group in groups
            if group.id is not None
        ]

    async def get_group(self, group_id: int) -> GroupDetails:
        async with self.uow() as uow:
            group = await _get(uow, group_id)
        [details] = await self._details([group])
        return details

    async def list_members(self, group_id: int, page: PageRequest) -> Page[Member]:
        """The group's members, sorted by email. Emails live in the user directory, so the
        page is cut after looking every member up."""
        async with self.uow() as uow:
            group = await _get(uow, group_id)
        profiles = await self.users.get_many({m.user_id for m in group.members})
        members = sorted(
            (Member.of(m, profiles[m.user_id]) for m in group.members),
            key=lambda m: (m.email, m.user_id),
        )
        return await paginate_list(members, page, lambda m: (m.email, m.user_id))

    async def create_group(self, name: str) -> GroupDetails:
        name = normalize_group_name(name)
        if not name:
            raise InvalidGroupNameError()
        async with self.uow() as uow:
            group = await uow.groups.add(name)
        [details] = await self._details([group])
        return details

    async def rename_group(self, group_id: int, name: str) -> GroupDetails:
        name = normalize_group_name(name)
        if not name:
            raise InvalidGroupNameError()
        async with self.uow() as uow:
            await _get(uow, group_id)
            await uow.groups.rename(group_id, name)
            group = await _get(uow, group_id)
        [details] = await self._details([group])
        return details

    async def delete_group(self, actor: User, group_id: int) -> None:
        """Removes the group with its memberships, roles and content. User accounts stay; the
        group's admins lose their grant on it but keep their own role."""
        actor.ensure_admin()
        async with self.uow() as uow:
            await _get(uow, group_id)
            await uow.groups.delete(group_id)
        # Grants belong to the auth module, so they go in its own transaction, after the group:
        # if this fails, the grants left behind point at nothing and give no access.
        await self.access.revoke_all(actor, group_id)

    async def add_member(self, group_id: int, email: str) -> Member:
        email = normalize_email(email)
        async with self.uow() as uow:
            await _get(uow, group_id)
            profile = await self.users.find_by_email(email)
            if profile is None:
                raise UnknownMemberError(email)
            await uow.groups.add_member(group_id, profile.id)
            membership = await uow.groups.get_membership(group_id, profile.id)
        assert membership is not None
        return Member.of(membership, profile)

    async def remove_member(self, group_id: int, user_id: int) -> None:
        async with self.uow() as uow:
            await _get(uow, group_id)
            await uow.groups.remove_member(group_id, user_id)

    async def set_member_permissions(
        self,
        group_id: int,
        user_id: int,
        permissions: collections.abc.Iterable[str],
    ) -> Member:
        granted = self._permissions(permissions)
        async with self.uow() as uow:
            group = await _get(uow, group_id)
            if group.membership(user_id) is None:
                raise NotAMemberError()
            await uow.groups.set_member_permissions(group_id, user_id, granted)
        return await self._member(group_id, user_id)

    async def set_member_role(self, group_id: int, user_id: int, role_id: int | None) -> Member:
        async with self.uow() as uow:
            group = await _get(uow, group_id)
            if role_id is not None:
                group.role(role_id)
            if group.membership(user_id) is None:
                raise NotAMemberError()
            await uow.groups.set_member_role(group_id, user_id, role_id)
        return await self._member(group_id, user_id)

    async def create_role(
        self,
        group_id: int,
        name: str,
        permissions: collections.abc.Iterable[str],
    ) -> GroupRole:
        granted = self._permissions(permissions)
        async with self.uow() as uow:
            await _get(uow, group_id)
            return await uow.groups.add_role(group_id, _role_name(name), granted)

    async def update_role(
        self,
        group_id: int,
        role_id: int,
        name: str,
        permissions: collections.abc.Iterable[str],
    ) -> GroupRole:
        granted = self._permissions(permissions)
        async with self.uow() as uow:
            (await _get(uow, group_id)).role(role_id)
            return await uow.groups.update_role(role_id, _role_name(name), granted)

    async def delete_role(self, group_id: int, role_id: int) -> None:
        async with self.uow() as uow:
            (await _get(uow, group_id)).role(role_id)
            await uow.groups.delete_role(role_id)

    # Group admins: users granted the group through the auth module. Admin-only.

    async def list_admins(self, actor: User, group_id: int) -> list[User]:
        async with self.uow() as uow:
            await _get(uow, group_id)
        return await self.access.list_admins(actor, group_id)

    async def add_admin(self, actor: User, group_id: int, user_id: int) -> User:
        """Makes the user a `user_admin` (if they're a plain user) and grants them this group."""
        async with self.uow() as uow:
            await _get(uow, group_id)
        return await self.access.add_admin(actor, group_id, user_id)

    async def remove_admin(self, actor: User, group_id: int, user_id: int) -> None:
        await self.access.remove_admin(actor, group_id, user_id)

    def _permissions(self, permissions: collections.abc.Iterable[str]) -> tuple[str, ...]:
        granted = tuple(sorted(set(permissions)))
        if unknown := sorted(set(granted) - self.known_permissions):
            raise UnknownPermissionError(unknown)
        return granted

    async def _member(self, group_id: int, user_id: int) -> Member:
        async with self.uow() as uow:
            membership = await uow.groups.get_membership(group_id, user_id)
        profiles = await self.users.get_many([user_id])
        assert membership is not None and user_id in profiles
        return Member.of(membership, profiles[user_id])

    async def _details(self, groups: list[Group]) -> list[GroupDetails]:
        """Fills in each member's name and email, from one directory lookup."""
        profiles = await self.users.get_many({m.user_id for g in groups for m in g.members})
        details = []
        for group in groups:
            assert group.id is not None
            members = [Member.of(m, profiles[m.user_id]) for m in group.members]
            details.append(
                GroupDetails(
                    id=group.id,
                    name=group.name,
                    members=sorted(members, key=lambda m: m.email),
                    roles=group.roles,
                )
            )
        return details


async def _get(uow: GroupsUnitOfWork, group_id: int) -> Group:
    group = await uow.groups.get(group_id)
    if group is None:
        raise GroupNotFoundError(group_id)
    return group


def _role_name(name: str) -> str:
    name = normalize_group_name(name)
    if not name:
        raise InvalidRoleNameError()
    return name
