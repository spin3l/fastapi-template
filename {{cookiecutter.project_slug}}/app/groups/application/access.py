import collections.abc
import dataclasses

from app.auth.domain.exceptions import ForbiddenError
from app.auth.domain.user import User
from app.groups.application.ports.resource_access import ResourceAccess
from app.groups.application.ports.unit_of_work import GroupsUnitOfWork
from app.groups.domain.exceptions import GroupNotFoundError


@dataclasses.dataclass(frozen=True, slots=True)
class GroupAccess:
    """Who may use what a group owns."""

    uow: collections.abc.Callable[[], GroupsUnitOfWork]
    access: ResourceAccess

    async def ensure(self, actor: User, group_id: int, permission: str | None = None) -> None:
        """Admins and the group's admins always pass. Members pass for reads
        (`permission=None`), and for writes only when they hold `permission`.

        Raises `GroupNotFoundError` for a missing group, but only to those who could manage it:
        anyone else gets `ForbiddenError` either way, so ids don't reveal which groups exist.
        """
        async with self.uow() as uow:
            group = await uow.groups.get(group_id)

        if await self.access.can_manage(actor, group_id):
            if group is None:
                raise GroupNotFoundError(group_id)
            return

        assert actor.id is not None
        granted = None if group is None else group.permissions_of(actor.id)
        if granted is None or (permission is not None and permission not in granted):
            raise ForbiddenError()
