from fastapi import FastAPI, status

from app.shared.infrastructure.http.errors import register_domain_errors

# Sorted separately so the import order doesn't depend on the module name.
# isort: split
from app.{{ cookiecutter.module_name }}.domain import exceptions

_STATUS_CODES: dict[type[Exception], int] = {
    exceptions.{{ cookiecutter.__entity_class }}NameTakenError: status.HTTP_409_CONFLICT,
}


def register_exception_handlers(app: FastAPI) -> None:
    register_domain_errors(app, exceptions.{{ cookiecutter.__entity_class }}Error, _STATUS_CODES)
