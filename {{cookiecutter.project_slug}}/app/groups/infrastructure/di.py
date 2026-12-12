"""The groups module's providers: members are auth users, group admins are auth grants."""

import collections.abc

from dependency_injector import containers, providers

from app.groups.application import GroupAccess, GroupService
from app.groups.application.ports import GroupsUnitOfWork, ResourceAccess, UserDirectory
from app.groups.infrastructure.auth import AuthResourceAccess, AuthUserDirectory
from app.groups.infrastructure.persistence import SqlAlchemyGroupsUnitOfWork
from app.shared.infrastructure import unit_of_work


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
