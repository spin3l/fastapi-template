import typing

from app.auth.domain.roles import ResourceGrant


class ResourceGrantRepository(typing.Protocol):
    async def exists(self, grant: ResourceGrant) -> bool: ...

    async def list_for_user(self, user_id: int) -> list[ResourceGrant]: ...

    async def list_user_ids_for_resource(self, resource_type: str, resource_id: str) -> list[int]:
        """Ids of the users granted this resource, ascending."""
        ...

    async def add(self, grant: ResourceGrant) -> None:
        """Idempotent: adding an existing grant is a no-op."""
        ...

    async def delete(self, grant: ResourceGrant) -> None:
        """Idempotent: deleting a missing grant is a no-op."""
        ...

    async def delete_for_user(self, user_id: int) -> None: ...

    async def delete_for_resource(self, resource_type: str, resource_id: str) -> None:
        """Every user's grant on this resource, e.g. once the resource is gone."""
        ...
