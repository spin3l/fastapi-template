from app.shared.domain.exceptions import DomainError


class {{ cookiecutter.__entity_class }}Error(DomainError):
    message = "{{ cookiecutter.__entity_label }} error"


class {{ cookiecutter.__entity_class }}NameTakenError({{ cookiecutter.__entity_class }}Error):
    message = "This group already has a {{ cookiecutter.__entity_label }} with that name"
