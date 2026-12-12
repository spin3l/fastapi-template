import collections.abc
import dataclasses
import typing

from sqlalchemy import select

from app.groups.application.ports.group_scoped_repository import GroupScopedRepository
from app.groups.domain.group_owned import GroupOwned
from app.groups.infrastructure.scoped.record import GroupOwnedRecord
from app.shared.domain.pagination import Page, PageRequest
from app.shared.infrastructure.persistence.repository import GenericRepository


@dataclasses.dataclass(frozen=True, slots=True)
class SqlAlchemyGroupScopedRepository[E: GroupOwned, M: GroupOwnedRecord[typing.Any]](
    GenericRepository[E, M],
    GroupScopedRepository[E],
):
    """Serves any model built on `GroupOwnedRecord`, inside a unit of work's session: it
    flushes but never commits. Every read and write is scoped to a group."""

    @typing.override
    def get_ordering(self) -> tuple[str, ...]:
        return tuple(column.key for column in self.model.list_order())

    @typing.override
    async def list_for_group(self, group_id: int) -> list[E]:
        return await self.list_objects(group_id=group_id)

    @typing.override
    async def list_page(self, group_id: int, page: PageRequest) -> Page[E]:
        return await self.page_objects(page, group_id=group_id)

    @typing.override
    async def get(self, group_id: int, entity_id: int) -> E | None:
        model = await self.get_object(entity_id, group_id=group_id)
        return None if model is None else self.to_domain(model)

    @typing.override
    async def add(self, entity: E) -> E:
        return self.to_domain(await self.perform_create(entity))

    @typing.override
    async def update(self, entity: E) -> E:
        return self.to_domain(await self.perform_update(entity, group_id=entity.group_id))

    @typing.override
    async def delete(self, group_id: int, entity_id: int) -> None:
        # Through the ORM, not one DELETE, so its relationships' cascades run.
        if (model := await self.get_object(entity_id, group_id=group_id)) is not None:
            await self.session.delete(model)
            await self.session.flush()

    @typing.override
    async def existing_ids(
        self,
        group_id: int,
        entity_ids: collections.abc.Collection[int],
    ) -> set[int]:
        found = await self.session.scalars(
            select(self.model.id)
            .where(self.model.group_id == group_id)
            .where(self.model.id.in_(entity_ids)),
        )
        return set(found)

    @typing.override
    async def build(self, entity: E) -> M:
        model = self.model()
        model.group_id = entity.group_id
        model.created_by = entity.created_by
        await self.apply(model, entity)
        return model

    @typing.override
    async def apply(self, model: M, entity: E) -> None:
        await model.apply(entity, self.session)
