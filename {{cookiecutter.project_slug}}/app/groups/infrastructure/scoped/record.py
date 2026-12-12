import typing

from sqlalchemy import ForeignKey
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute, Mapped, mapped_column

from app.shared.infrastructure.persistence.columns import IdMixin, TimestampsMixin


class GroupOwnedRecord[E](IdMixin, TimestampsMixin):
    """Mixin with the columns behind `GroupOwned`. Each model adds its own fields and says how to
    convert: `to_domain()` builds the entity, `apply()` copies an entity's content fields in."""

    group_id: Mapped[int] = mapped_column(
        ForeignKey("groups.id", ondelete="CASCADE"),
        index=True,
    )

    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
    )

    @classmethod
    def list_order(cls) -> tuple[InstrumentedAttribute[typing.Any], ...]:
        """Columns lists are sorted by. Ends with the unique `id`, as cursors need."""
        return (typing.cast(InstrumentedAttribute[typing.Any], cls.id),)

    def owned_fields(self) -> dict[str, typing.Any]:
        return {
            "id": self.id,
            "group_id": self.group_id,
            "created_by": self.created_by,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    def to_domain(self) -> E:
        raise NotImplementedError

    async def apply(self, entity: E, session: AsyncSession) -> None:
        raise NotImplementedError
