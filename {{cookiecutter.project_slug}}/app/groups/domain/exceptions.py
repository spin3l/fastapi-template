from app.shared.domain.exceptions import DomainError


class GroupError(DomainError):
    message = "Group error"


class GroupNotFoundError(GroupError):
    def __init__(self, group_id: int) -> None:
        super().__init__(f"No group with id {group_id}")
        self.group_id = group_id


class GroupNameTakenError(GroupError):
    message = "A group with that name already exists"


class InvalidGroupNameError(GroupError):
    message = "Group name can't be empty"


class NotAMemberError(GroupError):
    message = "That user isn't a member of this group"


class UnknownMemberError(GroupError):
    def __init__(self, email: str) -> None:
        super().__init__(f"No user with email {email!r}; they must sign in once first")
        self.email = email


class RoleNotFoundError(GroupError):
    message = "This group has no such role"


class RoleNameTakenError(GroupError):
    message = "This group already has a role with that name"


class InvalidRoleNameError(GroupError):
    message = "Role name can't be empty"


class UnknownPermissionError(GroupError):
    def __init__(self, permissions: list[str]) -> None:
        super().__init__(f"Unknown permissions: {permissions}")
        self.permissions = permissions


# Raised by the group-scoped models (`GroupScopedService`), whichever module defines them.


class EntityNotFoundError(GroupError):
    def __init__(self, kind: str, entity_id: int) -> None:
        super().__init__(f"No {kind} with id {entity_id} in this group")
        self.kind = kind
        self.entity_id = entity_id


class InvalidRelationError(GroupError):
    """A referenced id doesn't exist, or belongs to another group."""

    def __init__(self, field: str, missing_ids: list[int]) -> None:
        super().__init__(f"Unknown ids in {field!r} for this group: {missing_ids}")
        self.field = field
        self.missing_ids = missing_ids
