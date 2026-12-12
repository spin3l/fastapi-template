"""One generic service for every group-shared model, composed with its relations.

The service runs on its module's unit of work (`U`) and picks its repositories from it with
getters (e.g. `operator.attrgetter("orders")`), so every check and write of a use case shares
one transaction.
"""

import collections.abc
import dataclasses
import typing

from app.groups.application.ports.group_scoped_repository import GroupScopedRepository
from app.groups.domain.exceptions import EntityNotFoundError, InvalidRelationError
from app.groups.domain.group_owned import GroupOwned
from app.shared.application.ports.unit_of_work import UnitOfWork
from app.shared.domain.pagination import Page, PageRequest


@dataclasses.dataclass(frozen=True, slots=True)
class Relation[U: UnitOfWork]:
    """`field` on the entity holds ids (an `int | None` or a list) of rows in `target`.

    Checked on every write, so a model can only point at rows of its own group.
    """

    field: str
    target: collections.abc.Callable[[U], GroupScopedRepository[typing.Any]]

    def ids(self, entity: GroupOwned) -> set[int]:
        value = getattr(entity, self.field)
        if value is None:
            return set()
        if isinstance(value, int):
            return {value}
        return set(typing.cast(collections.abc.Iterable[int], value))

    async def check(self, uow: U, group_id: int, wanted: set[int]) -> None:
        """Raises `InvalidRelationError` unless every id in `wanted` is a row of the group."""
        if not wanted:
            return
        found = await self.target(uow).existing_ids(group_id, wanted)
        if missing := sorted(wanted - found):
            raise InvalidRelationError(self.field, missing)


@dataclasses.dataclass(frozen=True, slots=True)
class GroupScopedService[E: GroupOwned, U: UnitOfWork]:
    kind: str
    uow: collections.abc.Callable[[], U]
    repository: collections.abc.Callable[[U], GroupScopedRepository[E]]
    relations: collections.abc.Sequence[Relation[U]] = ()

    async def list_all(self, group_id: int) -> list[E]:
        async with self.uow() as uow:
            return await self.repository(uow).list_for_group(group_id)

    async def list_page(self, group_id: int, page: PageRequest) -> Page[E]:
        async with self.uow() as uow:
            return await self.repository(uow).list_page(group_id, page)

    async def get(self, group_id: int, entity_id: int) -> E:
        async with self.uow() as uow:
            return await self._get(uow, group_id, entity_id)

    async def create(self, entity: E) -> E:
        async with self.uow() as uow:
            await self._check_relations(uow, entity)
            return await self.repository(uow).add(entity)

    async def update(self, entity: E) -> E:
        assert entity.id is not None
        async with self.uow() as uow:
            await self._get(uow, entity.group_id, entity.id)
            await self._check_relations(uow, entity)
            return await self.repository(uow).update(entity)

    async def delete(self, group_id: int, entity_id: int) -> None:
        async with self.uow() as uow:
            await self._get(uow, group_id, entity_id)
            await self.repository(uow).delete(group_id, entity_id)

    async def delete_many(self, group_id: int, entity_ids: collections.abc.Collection[int]) -> int:
        """Deletes every row of `entity_ids`, or none: one not in the group is not found.

        Returns how many were deleted.
        """
        wanted = set(entity_ids)
        async with self.uow() as uow:
            repository = self.repository(uow)
            if missing := sorted(wanted - await repository.existing_ids(group_id, wanted)):
                raise EntityNotFoundError(self.kind, missing[0])
            for entity_id in sorted(wanted):
                await repository.delete(group_id, entity_id)
        return len(wanted)

    async def _get(self, uow: U, group_id: int, entity_id: int) -> E:
        entity = await self.repository(uow).get(group_id, entity_id)
        if entity is None:
            raise EntityNotFoundError(self.kind, entity_id)
        return entity

    async def _check_relations(self, uow: U, entity: E) -> None:
        for relation in self.relations:
            await relation.check(uow, entity.group_id, relation.ids(entity))
