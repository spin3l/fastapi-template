from fastapi import FastAPI, status

from app.groups.domain import exceptions
from app.shared.infrastructure.http.errors import register_domain_errors

_STATUS_CODES: dict[type[Exception], int] = {
    exceptions.GroupNotFoundError: status.HTTP_404_NOT_FOUND,
    exceptions.GroupNameTakenError: status.HTTP_409_CONFLICT,
    exceptions.UnknownMemberError: status.HTTP_404_NOT_FOUND,
    exceptions.NotAMemberError: status.HTTP_404_NOT_FOUND,
    exceptions.RoleNotFoundError: status.HTTP_404_NOT_FOUND,
    exceptions.RoleNameTakenError: status.HTTP_409_CONFLICT,
    exceptions.UnknownPermissionError: status.HTTP_422_UNPROCESSABLE_CONTENT,
    exceptions.EntityNotFoundError: status.HTTP_404_NOT_FOUND,
    exceptions.InvalidRelationError: status.HTTP_422_UNPROCESSABLE_CONTENT,
}


def register_exception_handlers(app: FastAPI) -> None:
    register_domain_errors(app, exceptions.GroupError, _STATUS_CODES)
