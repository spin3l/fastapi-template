"""The groups module's providers: members are auth users, group admins are auth grants."""

import collections.abc

from dependency_injector import containers, providers

from app.groups.application.access import GroupAccess
from app.groups.application.ports.resource_access import ResourceAccess
from app.groups.application.ports.unit_of_work import GroupsUnitOfWork
from app.groups.application.ports.user_directory import UserDirectory
from app.groups.application.service import GroupService
from app.groups.infrastructure.auth.resource_access import AuthResourceAccess
from app.groups.infrastructure.auth.user_directory import AuthUserDirectory
from app.groups.infrastructure.persistence.unit_of_work import SqlAlchemyGroupsUnitOfWork
from app.shared.infrastructure.di import unit_of_work


class GroupsContainer(containers.DeclarativeContainer):
    shared = providers.DependenciesContainer()
    auth = providers.DependenciesContainer()

    # Permissions are defined by the modules above that check them, so the root container
    # passes them in.
    known_permissions: providers.Dependency[frozenset[str]] = providers.Dependency(
        instance_of=frozenset,
    )

    groups_uow: providers.Factory[collections.abc.Callable[[], GroupsUnitOfWork]] = unit_of_work(
        SqlAlchemyGroupsUnitOfWork,
        shared.session_factory,
    )

    user_directory: providers.Factory[UserDirectory] = providers.Factory(
        AuthUserDirectory,
        users=auth.user_lookup,
    )

    resource_access: providers.Factory[ResourceAccess] = providers.Factory(
        AuthResourceAccess,
        authorization=auth.authorization_service,
    )

    group_service: providers.Factory[GroupService] = providers.Factory(
        GroupService,
        uow=groups_uow,
        users=user_directory,
        access=resource_access,
        known_permissions=known_permissions,
    )

    group_access: providers.Factory[GroupAccess] = providers.Factory(
        GroupAccess,
        uow=groups_uow,
        access=resource_access,
    )
