import dataclasses
import types
import typing

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


@dataclasses.dataclass(slots=True)
class SqlAlchemyUnitOfWork:
    """Base for every module's unit of work.

    Mutable: each `async with` opens a session, and `_bind` builds the module's repositories on
    it. Commits on a clean exit, rolls back on an exception, always closes the session.
    """

    session_factory: async_sessionmaker[AsyncSession]
    _session: AsyncSession | None = dataclasses.field(init=False, default=None)

    def _bind(self, session: AsyncSession) -> None:
        """Point the module's repository attributes at `session`."""
        raise NotImplementedError

    async def __aenter__(self) -> typing.Self:
        self._session = self.session_factory()
        self._bind(self._session)
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: types.TracebackType | None,
    ) -> None:
        assert self._session is not None, "Use the unit of work as `async with`"
        try:
            if exc_type is None:
                await self._session.commit()
            else:
                await self._session.rollback()
        finally:
            await self._session.close()
            self._session = None
