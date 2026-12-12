import typing

from sqlalchemy import String, UniqueConstraint
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute, Mapped, mapped_column

from app.groups.infrastructure.scoped.record import GroupOwnedRecord
from app.shared.infrastructure.persistence.db import Base

# Sorted separately so the import order doesn't depend on the module name.
# isort: split
from app.{{ cookiecutter.module_name }}.domain.{{ cookiecutter.entity_name }} import {{ cookiecutter.__entity_class }}


class {{ cookiecutter.__entity_class }}Model(
    GroupOwnedRecord[{{ cookiecutter.__entity_class }}],
    Base,
):
    __tablename__ = "{{ cookiecutter.module_name }}"
    __table_args__ = (UniqueConstraint("group_id", "name"),)

    name: Mapped[str] = mapped_column(
        String(255),
    )

    value: Mapped[int] = mapped_column(
        default=0,
    )

    @classmethod
    def list_order(cls) -> tuple[InstrumentedAttribute[typing.Any], ...]:
        """By name; the unique id last, as cursors need."""
        return (
            typing.cast(InstrumentedAttribute[typing.Any], cls.name),
            typing.cast(InstrumentedAttribute[typing.Any], cls.id),
        )

    def to_domain(self) -> {{ cookiecutter.__entity_class }}:
        return {{ cookiecutter.__entity_class }}(
            name=self.name,
            value=self.value,
            **self.owned_fields(),
        )

    async def apply(
        self,
        entity: {{ cookiecutter.__entity_class }},
        session: AsyncSession,
    ) -> None:
        self.name = entity.name
        self.value = entity.value
