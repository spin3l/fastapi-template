import datetime
import typing

import pydantic

from app.shared.infrastructure.http.schemas import BaseSchema

Name = typing.Annotated[
    str,
    pydantic.StringConstraints(strip_whitespace=True, min_length=1, max_length=255),
]


class {{ cookiecutter.__entity_class }}Write(BaseSchema):
    """Creating or replacing one."""

    name: Name
    value: int = 0


class {{ cookiecutter.__entity_class }}Response(BaseSchema):
    id: int
    group_id: int
    name: str
    value: int
    created_by: int | None
    created_at: datetime.datetime | None
    updated_at: datetime.datetime | None
