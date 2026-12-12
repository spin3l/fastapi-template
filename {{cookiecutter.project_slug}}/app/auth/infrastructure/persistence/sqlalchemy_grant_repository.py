import dataclasses
import typing

from app.auth.application.ports.resource_grant_repository import ResourceGrantRepository
from app.auth.domain.roles import ResourceGrant
from app.auth.infrastructure.persistence.orm import ResourceGrantModel
from app.shared.infrastructure.persistence.repository import GenericRepository


@dataclasses.dataclass(frozen=True, slots=True)
class SqlAlchemyResourceGrantRepository(
    GenericRepository[ResourceGrant, ResourceGrantModel],
    ResourceGrantRepository,
):
    """Runs inside a `SqlAlchemyUnitOfWork` session; it flushes but never commits."""

    model: type[ResourceGrantModel] = ResourceGrantModel
    ordering = ("resource_type", "resource_id")

    @typing.override
    async def exists(self, grant: ResourceGrant) -> bool:
        return await self.get_object(self._key(grant)) is not None

    @typing.override
    async def list_for_user(self, user_id: int) -> list[ResourceGrant]:
        return await self.list_objects(user_id=user_id)

    @typing.override
    async def list_user_ids_for_resource(self, resource_type: str, resource_id: str) -> list[int]:
        grants = await self.list_objects(resource_type=resource_type, resource_id=resource_id)
        return sorted(grant.user_id for grant in grants)

    @typing.override
    async def add(self, grant: ResourceGrant) -> None:
        await self.session.merge(ResourceGrantModel.from_domain(grant))
        await self.flush()

    @typing.override
    async def delete(self, grant: ResourceGrant) -> None:
        if (model := await self.get_object(self._key(grant))) is not None:
            await self.session.delete(model)
            await self.flush()

    @typing.override
    async def delete_for_user(self, user_id: int) -> None:
        await self.destroy_where(user_id=user_id)

    @typing.override
    async def delete_for_resource(self, resource_type: str, resource_id: str) -> None:
        await self.destroy_where(resource_type=resource_type, resource_id=resource_id)

    @staticmethod
    def _key(grant: ResourceGrant) -> tuple[int, str, str]:
        return (grant.user_id, grant.resource_type, grant.resource_id)
