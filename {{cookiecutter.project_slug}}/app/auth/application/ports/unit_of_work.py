import typing

{% if cookiecutter.__password %}
from app.auth.application.ports.attempt_repository import AttemptRepository
{% endif %}
from app.auth.application.ports.resource_grant_repository import ResourceGrantRepository
from app.auth.application.ports.user_repository import UserRepository
from app.shared.application.ports.unit_of_work import UnitOfWork


class AuthUnitOfWork(UnitOfWork, typing.Protocol):
    users: UserRepository
    grants: ResourceGrantRepository
{% if cookiecutter.__password %}
    attempts: AttemptRepository
{% endif %}
