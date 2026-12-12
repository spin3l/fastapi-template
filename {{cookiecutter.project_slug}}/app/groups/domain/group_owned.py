"""Pieces every group-shared model is assembled from. A new model subclasses `GroupOwned`."""

import dataclasses
import datetime


@dataclasses.dataclass(kw_only=True, slots=True)
class Timestamped:
    created_at: datetime.datetime | None = None
    updated_at: datetime.datetime | None = None


@dataclasses.dataclass(kw_only=True, slots=True)
class GroupOwned(Timestamped):
    """Shared by every member of `group_id`."""

    group_id: int
    id: int | None = None
    # Who created it; kept for history, not used for access.
    created_by: int | None = None
