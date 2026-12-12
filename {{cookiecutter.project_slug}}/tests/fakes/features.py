import dataclasses
import typing

import pydantic

from app.features.application.ports.feature_flags import FeatureFlagProvider


@dataclasses.dataclass
class FakeFeatureFlags(FeatureFlagProvider):
    flags: dict[str, typing.Any] = dataclasses.field(default_factory=dict)

    @typing.override
    def get_value[T: pydantic.BaseModel | str | bool](self, feature_name: str, default: T) -> T:
        return typing.cast(T, self.flags.get(feature_name, default))
