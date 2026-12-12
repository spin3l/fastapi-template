import enum


class Permission(enum.StrEnum):
    """What a group's admins may let its members do here; every member may read.

    Given with `PUT /groups/{id}/members/{userId}/permissions` or a group role.
    """

    WRITE = "{{ cookiecutter.module_name }}.write"
