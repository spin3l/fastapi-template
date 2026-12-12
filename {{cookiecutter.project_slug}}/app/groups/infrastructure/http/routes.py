import dataclasses

from dependency_injector.wiring import inject
from fastapi import APIRouter, Depends, status

from app.auth.infrastructure.http.dependencies import (
    AdminUserDep,
    CurrentUserDep,
    require_resource_access,
)
from app.auth.infrastructure.http.schemas import UserResponse
from app.groups.domain.group import RESOURCE_TYPE, GroupDetails
from app.groups.infrastructure.http.dependencies import GroupServiceDep
from app.groups.infrastructure.http.schemas import (
    GroupAdminAddRequest,
    GroupResponse,
    GroupWriteRequest,
    MemberAddRequest,
    MemberPermissionsRequest,
    MemberResponse,
    MemberRoleRequest,
    MyGroupResponse,
    RoleResponse,
    RoleWriteRequest,
)
from app.shared.infrastructure.http.pagination import CursorPage, PageRequestDep

router = APIRouter(
    prefix="/groups",
    tags=["Groups"],
)

# Admins, or user admins granted this group.
_can_manage_group = [Depends(require_resource_access(RESOURCE_TYPE, "group_id"))]


def _group_response(group: GroupDetails) -> GroupResponse:
    return GroupResponse.model_validate(dataclasses.asdict(group))


@router.get("/", response_model=list[GroupResponse])
@inject
async def list_groups(actor: CurrentUserDep, groups: GroupServiceDep) -> list[GroupResponse]:
    """Admins see every group; user admins only the groups granted to them."""
    return [_group_response(g) for g in await groups.list_groups(actor)]


@router.get("/mine", response_model=list[MyGroupResponse])
@inject
async def list_my_groups(actor: CurrentUserDep, groups: GroupServiceDep) -> list[MyGroupResponse]:
    """Groups the signed-in user belongs to or manages. Open to every role."""
    return [
        MyGroupResponse.model_validate(dataclasses.asdict(g))
        for g in await groups.groups_for_user(actor)
    ]


@router.post("/", response_model=GroupResponse, status_code=status.HTTP_201_CREATED)
@inject
async def create_group(
    body: GroupWriteRequest,
    _: AdminUserDep,
    groups: GroupServiceDep,
) -> GroupResponse:
    return _group_response(await groups.create_group(body.name))


@router.get("/{group_id}", response_model=GroupResponse, dependencies=_can_manage_group)
@inject
async def get_group(group_id: int, groups: GroupServiceDep) -> GroupResponse:
    return _group_response(await groups.get_group(group_id))


@router.put("/{group_id}", response_model=GroupResponse, dependencies=_can_manage_group)
@inject
async def rename_group(
    group_id: int,
    body: GroupWriteRequest,
    groups: GroupServiceDep,
) -> GroupResponse:
    """Admins, or user admins granted this group."""
    return _group_response(await groups.rename_group(group_id, body.name))


@router.delete("/{group_id}", status_code=status.HTTP_204_NO_CONTENT)
@inject
async def delete_group(group_id: int, actor: AdminUserDep, groups: GroupServiceDep) -> None:
    """Removes the group with its memberships, roles and content. User accounts stay; the
    group's admins lose their grant on it but keep their own role."""
    await groups.delete_group(actor, group_id)


@router.get(
    "/{group_id}/members/page",
    response_model=CursorPage[MemberResponse],
    dependencies=_can_manage_group,
)
@inject
async def page_members(
    group_id: int,
    page: PageRequestDep,
    groups: GroupServiceDep,
) -> CursorPage[MemberResponse]:
    """One page of the group's members, by email."""
    found = await groups.list_members(group_id, page)
    members = found.map(lambda m: MemberResponse.model_validate(dataclasses.asdict(m)))
    return CursorPage[MemberResponse].of(members, page)


@router.post(
    "/{group_id}/members",
    response_model=MemberResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=_can_manage_group,
)
@inject
async def add_member(
    group_id: int,
    body: MemberAddRequest,
    groups: GroupServiceDep,
) -> MemberResponse:
    member = await groups.add_member(group_id, body.email)
    return MemberResponse.model_validate(dataclasses.asdict(member))


@router.delete(
    "/{group_id}/members/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=_can_manage_group,
)
@inject
async def remove_member(group_id: int, user_id: int, groups: GroupServiceDep) -> None:
    await groups.remove_member(group_id, user_id)


# Member permissions and roles: what members may write. Every member can always read.
# Roles are named permission sets a group's admins define, then give to members.


@router.put(
    "/{group_id}/members/{user_id}/permissions",
    response_model=MemberResponse,
    dependencies=_can_manage_group,
)
@inject
async def set_member_permissions(
    group_id: int,
    user_id: int,
    body: MemberPermissionsRequest,
    groups: GroupServiceDep,
) -> MemberResponse:
    member = await groups.set_member_permissions(group_id, user_id, body.permissions)
    return MemberResponse.model_validate(dataclasses.asdict(member))


@router.put(
    "/{group_id}/members/{user_id}/role",
    response_model=MemberResponse,
    dependencies=_can_manage_group,
)
@inject
async def set_member_role(
    group_id: int,
    user_id: int,
    body: MemberRoleRequest,
    groups: GroupServiceDep,
) -> MemberResponse:
    member = await groups.set_member_role(group_id, user_id, body.role_id)
    return MemberResponse.model_validate(dataclasses.asdict(member))


@router.post(
    "/{group_id}/roles",
    response_model=RoleResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=_can_manage_group,
)
@inject
async def create_role(
    group_id: int,
    body: RoleWriteRequest,
    groups: GroupServiceDep,
) -> RoleResponse:
    role = await groups.create_role(group_id, body.name, body.permissions)
    return RoleResponse.model_validate(dataclasses.asdict(role))


@router.put(
    "/{group_id}/roles/{role_id}",
    response_model=RoleResponse,
    dependencies=_can_manage_group,
)
@inject
async def update_role(
    group_id: int,
    role_id: int,
    body: RoleWriteRequest,
    groups: GroupServiceDep,
) -> RoleResponse:
    role = await groups.update_role(group_id, role_id, body.name, body.permissions)
    return RoleResponse.model_validate(dataclasses.asdict(role))


@router.delete(
    "/{group_id}/roles/{role_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=_can_manage_group,
)
@inject
async def delete_role(group_id: int, role_id: int, groups: GroupServiceDep) -> None:
    await groups.delete_role(group_id, role_id)


# Group admins: admin-only, backed by the auth module's resource grants.


@router.get("/{group_id}/admins", response_model=list[UserResponse])
@inject
async def list_group_admins(
    group_id: int,
    actor: AdminUserDep,
    groups: GroupServiceDep,
) -> list[UserResponse]:
    admins = await groups.list_admins(actor, group_id)
    return [UserResponse.model_validate(u, from_attributes=True) for u in admins]


@router.post(
    "/{group_id}/admins",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
@inject
async def add_group_admin(
    group_id: int,
    body: GroupAdminAddRequest,
    actor: AdminUserDep,
    groups: GroupServiceDep,
) -> UserResponse:
    """Makes the user a `user_admin` (if they're a plain user) and grants them this group."""
    user = await groups.add_admin(actor, group_id, body.user_id)
    return UserResponse.model_validate(user, from_attributes=True)


@router.delete("/{group_id}/admins/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
@inject
async def remove_group_admin(
    group_id: int,
    user_id: int,
    actor: AdminUserDep,
    groups: GroupServiceDep,
) -> None:
    await groups.remove_admin(actor, group_id, user_id)
