import dataclasses
import types
import typing


@dataclasses.dataclass(kw_only=True)
class InMemoryUnitOfWork:
    """Counts commits and rollbacks; the repositories it holds keep their state either way."""

    commits: int = 0
    rollbacks: int = 0

    async def __aenter__(self) -> typing.Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: types.TracebackType | None,
    ) -> None:
        if exc_type is None:
            self.commits += 1
        else:
            self.rollbacks += 1
