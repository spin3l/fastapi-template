import datetime
import typing

import pydantic

from app.shared.infrastructure.http.schemas import BaseSchema

GroupName = typing.Annotated[
    str,
    pydantic.StringConstraints(strip_whitespace=True, min_length=1, max_length=64),
]


class MemberResponse(BaseSchema):
    user_id: int
    email: str
    full_name: str
    # Given directly; the role's permissions come on top.
    permissions: list[str]
    role_id: int | None
    last_login_at: datetime.datetime | None


class RoleResponse(BaseSchema):
    id: int
    name: str
    permissions: list[str]


class GroupResponse(BaseSchema):
    id: int
    name: str
    members: list[MemberResponse]
    roles: list[RoleResponse]


class MyGroupResponse(BaseSchema):
    """A group as seen by the signed-in user."""

    id: int
    name: str
    # True for admins and the group's admins: every permission, plus member management.
    can_manage: bool
    # The user's permissions as a member, their role's included (empty when they only manage
    # the group).
    permissions: list[str]


class GroupWriteRequest(BaseSchema):
    """Creating or renaming a group."""

    name: GroupName


class MemberAddRequest(BaseSchema):
    email: pydantic.EmailStr


class GroupAdminAddRequest(BaseSchema):
    user_id: int


class MemberPermissionsRequest(BaseSchema):
    # Checked against what the modules define (e.g. "orders.write"); unknown ones are a 422.
    permissions: list[str]


class RoleWriteRequest(BaseSchema):
    name: GroupName
    permissions: list[str]


class MemberRoleRequest(BaseSchema):
    # None takes the member's role away.
    role_id: int | None


# A table's page holds at most 100 rows; some headroom for callers that batch differently.
MAX_BULK_IDS = 500


class BulkDeleteRequest(BaseSchema):
    ids: typing.Annotated[list[int], pydantic.Field(min_length=1, max_length=MAX_BULK_IDS)]


class DeletedResponse(BaseSchema):
    deleted: int
