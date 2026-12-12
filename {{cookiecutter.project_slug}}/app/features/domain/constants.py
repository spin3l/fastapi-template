import enum


class Features(enum.StrEnum):
    """Feature flags, by their ConfigCat key. Gate a router with `require_feature(Features.X)`."""

    {{ cookiecutter.module_name.upper() }} = "is{{ cookiecutter.__module_class }}Enabled"
