import collections.abc
import typing

from app.groups.domain.group_owned import GroupOwned
from app.shared.domain.pagination import Page, PageRequest


class GroupScopedRepository[E: GroupOwned](typing.Protocol):
    """Storage for one group-shared model, inside its module's unit of work. Every read is scoped
    to a group."""

    async def list_for_group(self, group_id: int) -> list[E]:
        """In the model's list order (by id unless the model says otherwise)."""
        ...

    async def list_page(self, group_id: int, page: PageRequest) -> Page[E]:
        """One page of `list_for_group`, with the group's total count."""
        ...

    async def get(self, group_id: int, entity_id: int) -> E | None: ...

    async def add(self, entity: E) -> E:
        """Assigns `id` and timestamps."""
        ...

    async def update(self, entity: E) -> E:
        """Replaces the content fields; `group_id`, `created_by` and `created_at` are kept."""
        ...

    async def delete(self, group_id: int, entity_id: int) -> None: ...

    async def existing_ids(
        self,
        group_id: int,
        entity_ids: collections.abc.Collection[int],
    ) -> set[int]:
        """The subset of `entity_ids` that exist in this group."""
        ...
