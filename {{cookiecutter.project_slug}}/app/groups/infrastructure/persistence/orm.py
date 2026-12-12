from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.infrastructure.persistence.columns import IdMixin
from app.shared.infrastructure.persistence.db import Base


class GroupModel(IdMixin, Base):
    __tablename__ = "groups"

    name: Mapped[str] = mapped_column(
        String(64),
        unique=True,
    )


class GroupRoleModel(IdMixin, Base):
    __tablename__ = "group_roles"
    __table_args__ = (UniqueConstraint("group_id", "name"),)

    group_id: Mapped[int] = mapped_column(
        ForeignKey("groups.id", ondelete="CASCADE"),
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(64),
    )

    permissions: Mapped[list[str]] = mapped_column(
        ARRAY(String(64)),
        default=list,
        server_default="{}",
    )


class GroupMemberModel(Base):
    __tablename__ = "group_members"

    group_id: Mapped[int] = mapped_column(
        ForeignKey("groups.id", ondelete="CASCADE"),
        primary_key=True,
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )

    permissions: Mapped[list[str]] = mapped_column(
        ARRAY(String(64)),
        default=list,
        server_default="{}",
    )

    role_id: Mapped[int | None] = mapped_column(
        ForeignKey("group_roles.id", ondelete="SET NULL"),
        default=None,
    )
