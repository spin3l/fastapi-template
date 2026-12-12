import dataclasses

from app.groups.domain.group_owned import GroupOwned


@dataclasses.dataclass(kw_only=True, slots=True)
class {{ cookiecutter.__entity_class }}(GroupOwned):
    """Belongs to a group and is shared by its members (see `GroupOwned`)."""

    name: str
    value: int = 0
