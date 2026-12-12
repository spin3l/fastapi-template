import dataclasses
import datetime

from app.groups.domain.exceptions import RoleNotFoundError

# Grants for this type (`ResourceGrant.resource_type`) make a user admin a group admin.
RESOURCE_TYPE = "group"


@dataclasses.dataclass(frozen=True, slots=True)
class GroupRole:
    """A named set of permissions defined inside one group, to give members in one go."""

    id: int
    name: str
    permissions: tuple[str, ...] = ()


@dataclasses.dataclass(frozen=True, slots=True)
class Membership:
    user_id: int
    # Opaque to this module: other modules define and check them (e.g. "orders.write").
    # Only the ones given directly; the role's come on top (see `Group.permissions_of`).
    permissions: tuple[str, ...] = ()
    role_id: int | None = None


@dataclasses.dataclass(frozen=True, slots=True)
class UserProfile:
    """A registered user, as far as groups need to know them."""

    id: int
    email: str
    full_name: str
    last_login_at: datetime.datetime | None = None


@dataclasses.dataclass(frozen=True, slots=True)
class Member:
    """A membership together with who the member is."""

    user_id: int
    email: str
    full_name: str
    permissions: tuple[str, ...] = ()
    role_id: int | None = None
    last_login_at: datetime.datetime | None = None

    @classmethod
    def of(cls, membership: Membership, profile: UserProfile) -> "Member":
        return cls(
            user_id=membership.user_id,
            email=profile.email,
            full_name=profile.full_name,
            permissions=membership.permissions,
            role_id=membership.role_id,
            last_login_at=profile.last_login_at,
        )


@dataclasses.dataclass(slots=True)
class Group:
    name: str
    id: int | None = None
    members: list[Membership] = dataclasses.field(default_factory=list)
    roles: list[GroupRole] = dataclasses.field(default_factory=list)

    def membership(self, user_id: int) -> Membership | None:
        return next((m for m in self.members if m.user_id == user_id), None)

    def role(self, role_id: int) -> GroupRole:
        """The group's role with this id; a role of another group counts as missing."""
        role = next((r for r in self.roles if r.id == role_id), None)
        if role is None:
            raise RoleNotFoundError()
        return role

    def permissions_of(self, user_id: int) -> tuple[str, ...] | None:
        """The member's own permissions plus their role's, or None when they aren't a member."""
        member = self.membership(user_id)
        if member is None:
            return None
        role = next((r for r in self.roles if r.id == member.role_id), None)
        granted = set(member.permissions) | set(role.permissions if role else ())
        return tuple(sorted(granted))


@dataclasses.dataclass(frozen=True, slots=True)
class GroupDetails:
    """A group with its members' names, as the group's admins see it."""

    id: int
    name: str
    members: list[Member]
    roles: list[GroupRole]


@dataclasses.dataclass(frozen=True, slots=True)
class MyGroup:
    """A group as seen by the signed-in user."""

    id: int
    name: str
    # True for admins and the group's admins: every permission, plus member management.
    can_manage: bool
    # Their permissions as a member, their role's included (empty when they only manage it).
    permissions: tuple[str, ...]


def normalize_group_name(name: str) -> str:
    return " ".join(name.split())
