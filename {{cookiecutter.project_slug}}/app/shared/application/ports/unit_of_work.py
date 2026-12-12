import types
import typing


class UnitOfWork(typing.Protocol):
    """One transaction per use case: commits on a clean exit, rolls back on an exception.

    Each module's unit of work extends this with the repositories it opens, e.g.
    `AuthUnitOfWork.users`. Services take a zero-arg factory and run each use case inside
    `async with self.uow() as uow:`.
    """

    async def __aenter__(self) -> typing.Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: types.TracebackType | None,
    ) -> None: ...
