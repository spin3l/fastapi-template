import dataclasses
import typing

from app.auth.application.authorization_service import AuthorizationService
from app.auth.domain.exceptions import ForbiddenError
from app.auth.domain.roles import ResourceGrant
from app.auth.domain.user import User
from app.groups.application.ports.resource_access import ResourceAccess
from app.groups.domain.group import RESOURCE_TYPE


@dataclasses.dataclass(frozen=True, slots=True)
class AuthResourceAccess(ResourceAccess):
    """Group admins are user admins holding a `ResourceGrant` of type `RESOURCE_TYPE`."""

    authorization: AuthorizationService

    @typing.override
    async def managed_group_ids(self, actor: User) -> set[int] | None:
        granted = await self.authorization.manageable_resource_ids(actor, RESOURCE_TYPE)
        return None if granted is None else {int(i) for i in granted if i.isdigit()}

    @typing.override
    async def can_manage(self, actor: User, group_id: int) -> bool:
        try:
            await self.authorization.ensure_can_manage(actor, RESOURCE_TYPE, str(group_id))
        except ForbiddenError:
            return False
        return True

    @typing.override
    async def list_admins(self, actor: User, group_id: int) -> list[User]:
        return await self.authorization.list_resource_admins(actor, RESOURCE_TYPE, str(group_id))

    @typing.override
    async def add_admin(self, actor: User, group_id: int, user_id: int) -> User:
        return await self.authorization.make_resource_admin(
            actor,
            user_id,
            RESOURCE_TYPE,
            str(group_id),
        )

    @typing.override
    async def remove_admin(self, actor: User, group_id: int, user_id: int) -> None:
        await self.authorization.revoke(
            actor,
            ResourceGrant(user_id=user_id, resource_type=RESOURCE_TYPE, resource_id=str(group_id)),
        )

    @typing.override
    async def revoke_all(self, actor: User, group_id: int) -> None:
        await self.authorization.revoke_resource(actor, RESOURCE_TYPE, str(group_id))
