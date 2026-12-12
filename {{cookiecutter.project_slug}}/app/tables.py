"""Imports every module's ORM models, so `Base.metadata` holds every table.

Foreign keys name tables by string (e.g. `"users.id"`), and each module's ORM stays private
to it, so a table another module points at is registered here, not by importing that module's
ORM. Imported by the composition root (`di.py`) and by Alembic's `env.py`.
"""

from app.auth.infrastructure.persistence import orm as _auth  # noqa: F401
from app.groups.infrastructure.persistence import orm as _groups  # noqa: F401
from app.shared.infrastructure.persistence.db import Base

# Sorted separately so the import order doesn't depend on the module name.
# isort: split
from app.{{ cookiecutter.module_name }}.infrastructure.persistence import orm as _example  # noqa: F401

metadata = Base.metadata
