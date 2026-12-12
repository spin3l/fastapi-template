import typing

from app.shared.application.ports import UnitOfWork

{% if cookiecutter.__password %}
from .attempt_repository import AttemptRepository
{% endif %}
from .resource_grant_repository import ResourceGrantRepository
from .user_repository import UserRepository


class AuthUnitOfWork(UnitOfWork, typing.Protocol):
    users: UserRepository
    grants: ResourceGrantRepository
{% if cookiecutter.__password %}
    attempts: AttemptRepository
{% endif %}
