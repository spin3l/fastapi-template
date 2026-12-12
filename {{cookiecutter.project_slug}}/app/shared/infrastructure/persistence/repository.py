"""Generic SQLAlchemy repositories, after Django REST framework's generic views and mixins
(https://www.cdrf.co).

`GenericRepository` plays `GenericAPIView`: the knobs (`model`, `ordering`, `integrity_error`) and
the hooks a subclass overrides (`get_statement`, `to_domain`, `build`, `apply`, `perform_*`). Each
mixin adds one public method built on those hooks, as `ListModelMixin`, `CreateModelMixin`, ... do,
and `ReadOnlyRepository` / `ModelRepository` bundle the usual mixes. An adapter subclasses a
bundle (or some mixins) and its port, and says which model it stores:

    @dataclasses.dataclass(frozen=True, slots=True)
    class SqlAlchemyOrderRepository(
        ModelRepository[Order, OrderModel],
        OrderRepository,
    ):
        model: type[OrderModel] = OrderModel

    DRF                                   here
    GenericAPIView.queryset               model, get_statement()
    GenericAPIView.filter_queryset()      filter_statement()
    GenericAPIView.get_object()           get_object()
    OrderingFilter.ordering               ordering ("-name": descending)
    pagination_class                      page_objects() (keyset pages)
    Serializer.to_representation()        to_domain()
    Serializer.create() / .update()       build() / apply()
    ListModelMixin.list()                 ListMixin.list_all()
    RetrieveModelMixin.retrieve()         RetrieveMixin.get()
    CreateModelMixin.perform_create()     CreateMixin.add() -> perform_create()
    UpdateModelMixin.perform_update()     UpdateMixin.update() -> perform_update()
    DestroyModelMixin.perform_destroy()   DestroyMixin.delete() -> perform_destroy()
    ReadOnlyModelViewSet                  ReadOnlyRepository
    ModelViewSet                          ModelRepository

Methods whose port signature differs (an owner id to scope by, another name) call the helpers
instead: `get_object`, `find`, `list_objects`, `page_objects`, `count`, `destroy_where`. They take
SQL conditions (`Model.at >= since`) and/or `column=value` filters (`owner_id=owner_id`).

Every repository runs inside a unit of work's session: it flushes but never commits.
"""

import dataclasses
import typing

from sqlalchemy import ColumnElement, Select, delete, func, inspect, select, tuple_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.domain.exceptions import DomainError
from app.shared.domain.pagination import Page, PageRequest
from app.shared.infrastructure.persistence.keyset import SortColumns, keyset_page

type Where = ColumnElement[bool]


class _ToDomain[E](typing.Protocol):
    def to_domain(self) -> E: ...


class _Applies[E](typing.Protocol):
    def apply(self, entity: E) -> None: ...


@dataclasses.dataclass(frozen=True, slots=True)
class GenericRepository[E, M]:
    """Stores domain entities `E` as rows of the ORM model `M`. Set `model` (a field, so one class
    can serve several models) and override the hooks the model needs."""

    session: AsyncSession
    model: type[M]

    ordering: typing.ClassVar[tuple[str, ...]] = ("id",)
    """Column names lists sort by; "-name" sorts descending. Pages need ascending columns that
    end with a unique one."""

    integrity_error: typing.ClassVar[type[DomainError] | None] = None
    """Raised, instead of SQLAlchemy's `IntegrityError`, when a flush breaks a constraint."""

    # Reading

    def get_statement(self) -> Select[tuple[M]]:
        """Every row this repository may read; the base of every query."""
        return select(self.model)

    def filter_statement(
        self,
        statement: Select[tuple[M]],
        *where: Where,
        **filter_by: typing.Any,
    ) -> Select[tuple[M]]:
        return statement.where(*where).filter_by(**filter_by)

    def get_ordering(self) -> tuple[str, ...]:
        return self.ordering

    def order_by(self) -> list[ColumnElement[typing.Any]]:
        """`get_ordering()` as columns for `ORDER BY`."""
        columns: list[ColumnElement[typing.Any]] = []
        for name in self.get_ordering():
            column = getattr(self.model, name.removeprefix("-"))
            columns.append(column.desc() if name.startswith("-") else column)
        return columns

    def keyset_order(self) -> SortColumns:
        """`get_ordering()` as the columns keyset pages sort by: ascending only."""
        ordering = self.get_ordering()
        if any(name.startswith("-") for name in ordering):
            raise TypeError(f"{type(self).__name__}: pages need ascending columns, got {ordering}")
        return tuple(getattr(self.model, name) for name in ordering)

    async def get_object(self, pk: typing.Any, **filter_by: typing.Any) -> M | None:
        """The row with primary key `pk` (a tuple for a composite key), if it also matches
        `filter_by`. Goes through the session's identity map."""
        model = await self.session.get(self.model, pk)
        if model is None or any(getattr(model, k) != v for k, v in filter_by.items()):
            return None
        return model

    async def find(self, *where: Where, **filter_by: typing.Any) -> E | None:
        """The one entity that matches, if any."""
        model = await self.session.scalar(
            self.filter_statement(self.get_statement(), *where, **filter_by),
        )
        return None if model is None else self.to_domain(model)

    async def list_objects(self, *where: Where, **filter_by: typing.Any) -> list[E]:
        """Every entity that matches, in `ordering`."""
        statement = self.filter_statement(self.get_statement(), *where, **filter_by)
        models = await self.session.scalars(statement.order_by(*self.order_by()))
        return [self.to_domain(model) for model in models]

    async def page_objects(
        self,
        page: PageRequest,
        *where: Where,
        **filter_by: typing.Any,
    ) -> Page[E]:
        """One keyset page of the entities that match, in `ordering`."""
        return await self.page_statement(
            self.filter_statement(self.get_statement(), *where, **filter_by),
            page,
        )

    async def page_statement(self, statement: Select[tuple[M]], page: PageRequest) -> Page[E]:
        """One keyset page of `statement`'s rows, in `ordering`."""
        found = await keyset_page(self.session, statement, self.keyset_order(), page)
        return found.map(self.to_domain)

    async def count(self, *where: Where, **filter_by: typing.Any) -> int:
        statement = self.filter_statement(self.get_statement(), *where, **filter_by)
        found = await self.session.scalar(select(func.count()).select_from(statement.subquery()))
        return int(found or 0)

    # Converting

    def to_domain(self, model: M) -> E:
        """The entity a row holds: the model's own `to_domain()` by default."""
        return typing.cast(_ToDomain[E], model).to_domain()

    async def build(self, entity: E) -> M:
        """A new row for `entity`, not yet in the session: a blank model, `apply()`ed."""
        model = self.model()
        await self.apply(model, entity)
        return model

    async def apply(self, model: M, entity: E) -> None:
        """Copies `entity`'s changeable fields into `model`: its own `apply(entity)` by default."""
        typing.cast(_Applies[E], model).apply(entity)

    def pk_of(self, entity: E) -> typing.Any:
        return typing.cast(typing.Any, entity).id

    # Writing

    async def flush(self, integrity_error: type[DomainError] | None = None) -> None:
        """Flushes, turning a broken constraint into `integrity_error` (default: the class's)."""
        try:
            await self.session.flush()
        except IntegrityError as exc:
            error = integrity_error or self.integrity_error
            if error is None:
                raise
            raise error() from exc

    async def perform_create(self, entity: E) -> M:
        model = await self.build(entity)
        self.session.add(model)
        await self.flush()
        return model

    async def perform_update(self, entity: E, **filter_by: typing.Any) -> M:
        model = await self.get_object(self.pk_of(entity), **filter_by)
        assert model is not None, "The service checks existence first"
        await self.apply(model, entity)
        await self.flush()
        return model

    async def perform_destroy(self, pk: typing.Any) -> None:
        """One `DELETE` statement: rows that point at it go by the database's `ON DELETE`."""
        columns = inspect(self.model, raiseerr=True).primary_key
        match = columns[0] == pk if len(columns) == 1 else tuple_(*columns) == tuple_(*pk)
        await self.session.execute(delete(self.model).where(match))

    async def destroy_where(self, *where: Where, **filter_by: typing.Any) -> int:
        """Deletes every row that matches, in one statement; returns how many."""
        result = await self.session.execute(delete(self.model).where(*where).filter_by(**filter_by))
        return int(getattr(result, "rowcount", 0) or 0)


class ListMixin[E, M](GenericRepository[E, M]):
    __slots__ = ()

    async def list_all(self) -> list[E]:
        return await self.list_objects()


class PageMixin[E, M](GenericRepository[E, M]):
    __slots__ = ()

    async def list_page(self, page: PageRequest) -> Page[E]:
        return await self.page_objects(page)


class RetrieveMixin[E, M](GenericRepository[E, M]):
    __slots__ = ()

    async def get(self, pk: typing.Any) -> E | None:
        model = await self.get_object(pk)
        return None if model is None else self.to_domain(model)


class CreateMixin[E, M](GenericRepository[E, M]):
    __slots__ = ()

    async def add(self, entity: E) -> E:
        """Stores a new entity; the result has its `id` and defaults."""
        return self.to_domain(await self.perform_create(entity))


class UpdateMixin[E, M](GenericRepository[E, M]):
    __slots__ = ()

    async def update(self, entity: E) -> E:
        return self.to_domain(await self.perform_update(entity))


class DestroyMixin[E, M](GenericRepository[E, M]):
    __slots__ = ()

    async def delete(self, pk: typing.Any) -> None:
        await self.perform_destroy(pk)


class ReadOnlyRepository[E, M](ListMixin[E, M], RetrieveMixin[E, M]):
    __slots__ = ()


class ModelRepository[E, M](
    ListMixin[E, M],
    RetrieveMixin[E, M],
    CreateMixin[E, M],
    UpdateMixin[E, M],
    DestroyMixin[E, M],
):
    __slots__ = ()
