"""The features module's providers: feature flags from ConfigCat."""

from configcatclient.configcatclient import ConfigCatClient
from dependency_injector import containers, providers

from app.features.application.ports import FeatureFlagProvider

from .configcat import ConfigCatFeatureFlags, create_configcat_client


class FeaturesContainer(containers.DeclarativeContainer):
    shared = providers.DependenciesContainer()

    configcat_client: providers.Resource[ConfigCatClient] = providers.Resource(
        create_configcat_client,
        sdk=shared.settings.provided.configcat_sdk,
        poll_interval_seconds=shared.settings.provided.configcat_poll_interval_seconds,
    )

    feature_flags: providers.Singleton[FeatureFlagProvider] = providers.Singleton(
        ConfigCatFeatureFlags,
        client=configcat_client,
    )
