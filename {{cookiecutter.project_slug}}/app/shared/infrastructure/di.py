"""Shared kit every module's container builds on: settings, logger, database."""

import functools
import typing

import structlog
from dependency_injector import containers, providers
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.shared import config, logs
from app.shared.infrastructure.persistence import db

SessionFactory = providers.Provider[async_sessionmaker[AsyncSession]]


def unit_of_work(cls: type, session_factory: SessionFactory) -> providers.Factory[typing.Any]:
    """A zero-arg callable that opens a new unit of work per use case.

    Built as a `partial` so the (async) session factory is resolved here; a provider delegate
    would return a Future.
    """
    return providers.Factory(functools.partial, cls, session_factory=session_factory)


class SharedContainer(containers.DeclarativeContainer):
    settings: providers.Singleton[config.Settings] = providers.Singleton(
        config.get_settings,
    )

    logger: providers.Singleton[structlog.stdlib.BoundLogger] = providers.Singleton(
        logs.create_logger,
    )

    db_engine: providers.Resource[AsyncEngine] = providers.Resource(
        db.create_engine,
        database_url=settings.provided.database_url,
    )

    session_factory: providers.Singleton[async_sessionmaker[AsyncSession]] = providers.Singleton(
        db.create_session_factory,
        engine=db_engine,
    )
