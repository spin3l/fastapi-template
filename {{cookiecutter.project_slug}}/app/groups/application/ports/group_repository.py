import collections.abc
import typing

from app.groups.domain.group import Group, GroupRole, Membership


class GroupRepository(typing.Protocol):
    """Runs inside a `GroupsUnitOfWork`."""

    async def list_groups(self, group_ids: collections.abc.Collection[int] | None) -> list[Group]:
        """All groups when `group_ids` is None, else only those ids. Sorted by name."""
        ...

    async def get(self, group_id: int) -> Group | None: ...

    async def add(self, name: str) -> Group:
        """Raises `GroupNameTakenError` when the name is in use."""
        ...

    async def rename(self, group_id: int, name: str) -> None:
        """Raises `GroupNameTakenError` when another group uses the name."""
        ...

    async def delete(self, group_id: int) -> None: ...

    async def get_membership(self, group_id: int, user_id: int) -> Membership | None: ...

    async def group_ids_of_member(self, user_id: int) -> list[int]:
        """Ids of every group the user is a member of."""
        ...

    async def add_member(self, group_id: int, user_id: int) -> None:
        """Idempotent: re-adding a member keeps their permissions."""
        ...

    async def remove_member(self, group_id: int, user_id: int) -> None:
        """Idempotent: removing a non-member is a no-op."""
        ...

    async def set_member_permissions(
        self,
        group_id: int,
        user_id: int,
        permissions: tuple[str, ...],
    ) -> None: ...

    async def set_member_role(self, group_id: int, user_id: int, role_id: int | None) -> None: ...

    async def add_role(self, group_id: int, name: str, permissions: tuple[str, ...]) -> GroupRole:
        """Raises `RoleNameTakenError` when the group already uses the name."""
        ...

    async def update_role(
        self,
        role_id: int,
        name: str,
        permissions: tuple[str, ...],
    ) -> GroupRole:
        """Raises `RoleNameTakenError` when the group already uses the name."""
        ...

    async def delete_role(self, role_id: int) -> None:
        """Members who had it are left without a role."""
        ...
