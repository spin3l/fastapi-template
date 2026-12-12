import typing

from app.auth.domain.user import User


class ResourceAccess(typing.Protocol):
    """Who administers which group: the roles and grants owned by the auth module.

    Methods that change admins check that `actor` may (admins only) and raise `ForbiddenError`.
    """

    async def managed_group_ids(self, actor: User) -> set[int] | None:
        """The groups `actor` administers; None means all of them (admins).

        Raises `ForbiddenError` for users who can't administer any group.
        """
        ...

    async def can_manage(self, actor: User, group_id: int) -> bool: ...

    async def list_admins(self, actor: User, group_id: int) -> list[User]: ...

    async def add_admin(self, actor: User, group_id: int, user_id: int) -> User:
        """Promotes a plain user to user admin first."""
        ...

    async def remove_admin(self, actor: User, group_id: int, user_id: int) -> None: ...

    async def revoke_all(self, actor: User, group_id: int) -> None:
        """Every admin's grant on the group, e.g. once it's deleted."""
        ...
