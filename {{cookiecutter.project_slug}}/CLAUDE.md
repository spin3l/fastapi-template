# {{ cookiecutter.project_name }}

FastAPI + SQLAlchemy (async) + dependency-injector, organized as a **hexagonal architecture**.
Python 3.13, managed with `uv`. Run `make check` (re-exports + ruff + import-linter + mypy
strict + pytest) before considering a change done. A pre-commit hook (`.pre-commit-config.yaml`)
runs the same checks plus file hygiene on every commit. Fix failures instead of bypassing them with `--no-verify`.

## Layout

```
app/
  main.py            # create_app() factory: middleware, routers, exception handlers, wiring
  handlers.py        # registers shared + every module's exception handlers
  di.py              # composition root: plugs every module's container into one `Container`
  tables.py          # imports every module's orm.py, so Base.metadata (and every FK) is complete
  shared/            # base classes every module builds on, plus config (Settings) and logs
    domain/          # DomainError, cursor pagination (Page, PageRequest, paginate)
    application/     # UnitOfWork port
    infrastructure/  # di.py (SharedContainer), persistence/{db,columns,keyset,repository,unit_of_work},
                     # http/{schemas,errors,health,pagination}
  alembic/           # migrations (hand-written or `make migration m="..."`)
  <module>/          # auth, features, groups, {{ cookiecutter.module_name }}, ...
    domain/          # entities (plain dataclasses), value objects, domain exceptions
    application/
      ports/         # typing.Protocol interfaces the core needs (repositories, providers, ...)
      service.py     # use cases; depend ONLY on ports + domain
    infrastructure/
      di.py          # <Module>Container: the ONLY place that picks this module's adapters
      http/          # driving adapter: routes.py, schemas.py (pydantic), dependencies.py, errors.py
      persistence/   # driven adapters: SQLAlchemy repos, orm.py (models + to/from_domain), unit of work
      <vendor>/      # other driven adapters (google/, security/, configcat.py, ...)
tests/
  fakes/<module>.py  # in-memory fakes implementing each module's ports and unit of work
  conftest.py        # `client` fixture overrides container providers with fakes
scripts/
  reexports.py       # writes every package's __init__.py (`make inits`)
```

## Modules

Each module may import only modules below it (import-linter enforces it):

```
{{ cookiecutter.module_name }}
groups
auth | features
shared
```

- A module's `infrastructure/persistence` is private: other modules reach its data through its
  application layer (e.g. auth's `UserLookup`), via an adapter in their own infrastructure.
- Other modules' `domain` (e.g. auth's `User` as the `actor`, `ForbiddenError`) and
  `application` are fair game for the modules above them.

## Rules (import-linter enforces the first two; a hook runs it after every edit)

- **Dependencies point inwards:** `infrastructure → application → domain`. Domain and application
  never import fastapi, sqlalchemy, httpx, jwt, pwdlib, configcatclient, dependency_injector or `app.di`.
- **`__init__.py` files are generated, never hand-written.** `scripts/reexports.py` (`make
  inits`; the hook runs it after every edit, `make lint` checks it) gives each package an
  `__init__.py` re-exporting the public names of the modules directly in it. To change what a
  module exports, give it an `__all__`; lowercase variables (`router`, `logger`) are never
  re-exported unless listed there. `app/__init__.py` stays empty and `app/alembic/` has none
  (`[tool.reexports]` in `pyproject.toml`).
- **Imports:** import from the package, not the file: `from app.auth.domain import User`, not
  `from app.auth.domain.user import User`. Inside a package, import its sibling modules
  relatively (`from .orm import UserModel`), and anything from a package above it by its full
  module path (`from app.auth.infrastructure.di import AuthContainer`), never through that
  package's `__init__.py`: it is still half-imported at that point (circular import).
- **Ports are `typing.Protocol`** with plain names (`UserRepository`, not `IUserRepository`).
  Adapters subclass the port explicitly and mark methods with `@typing.override`.
- **Adapters are `@dataclasses.dataclass(frozen=True, slots=True)`** with their dependencies as
  fields, whenever possible. Build derived state with `dataclasses.field(init=False,
  default_factory=...)`. Drop `frozen` only when the adapter must change its own state
  (e.g. `SqlAlchemyUnitOfWork` opens a session per `async with`), but keep `slots=True`.
- **Domain objects are dataclasses, not ORM models or pydantic.** ORM models live in
  `infrastructure/persistence/orm.py`, build on the mixins in `shared/infrastructure/persistence/
  columns.py` (`IdMixin`, `TimestampsMixin`, `association_table`, ...) and convert with
  `to_domain()` / `from_domain()`. Register a new `orm.py` in `app/tables.py`.
- **Repositories** build on `shared/infrastructure/persistence/repository.py`
  (`GenericRepository` and its mixins, after Django REST framework's generic views) instead of
  hand-written CRUD.
- **Lists are cursor-paginated:** take `PageRequestDep` and return `CursorPage[Schema].of(page,
  request)` (`shared/infrastructure/http/pagination.py`); repositories page with
  `page_objects()` (keyset, in the database) or `paginate_list()` (in memory).
- **HTTP schemas live in `infrastructure/http/schemas.py`** and extend
  `shared.infrastructure.http.schemas.BaseSchema`
  (camelCase aliases). Exception: OAuth2 token responses stay snake_case.
- **Routes never call driven ports directly**; they go through an application service.
- **Transactions:** a service runs each use case inside `async with self.uow() as uow:`, which
  commits on success and rolls back on error. Each module has its own unit of work: a port
  extending `shared.application.ports.unit_of_work.UnitOfWork` with its repositories (e.g.
  `AuthUnitOfWork.users`) and an adapter subclassing `SqlAlchemyUnitOfWork` that builds them in
  `_bind(session)`. A use case that spans modules uses one unit of work per module, in turn.
  Repositories receive the session, `flush()` but never commit, and turn unique-constraint
  `IntegrityError`s into domain exceptions (`integrity_error = ...`). Keep slow work (hashing,
  HTTP calls) outside the `async with`.
- **Errors:** domain and application code raise domain exceptions (`domain/exceptions.py`, all
  under one module base class that extends `shared.domain.exceptions.DomainError`); routes never
  raise `HTTPException`; each module's `http/errors.py` maps them to status codes with
  `register_domain_errors(app, ModuleError, {...})` in a `register_exception_handlers(app)`
  function, which is called from `app/handlers.py`. Build other responses with
  `shared.infrastructure.http.errors.error_response` so every error body is
  `{"detail": ..., "code": ...}`. Unhandled exceptions are logged and returned as a generic 500.
- **Wiring a new adapter:** add a provider to the module's `infrastructure/di.py` container,
  typed as the port (`providers.Singleton[Port]`). Use `providers.Resource` for anything that must
  be closed on shutdown (clients, engines). What a module needs from another (or from `shared`)
  it declares as `providers.DependenciesContainer()` / `providers.Dependency()`, and `app/di.py`
  passes it in. `Provide[...]` names the module's own container (`Provide[AuthContainer.x]`).
  Add a new module's container to `Container` and to `wire()` in `app/di.py`, and any module
  using `Provide[...]` to `di.wire(...)` in `main.py`. In tests, override through the root:
  `container.auth.auth_uow.override(...)`.
- **Feature flags:** gate routers with `dependencies=[Depends(require_feature(Features.X))]`.
- **Auth:** protect routes with `CurrentUserDep` from `app/auth/infrastructure/http/dependencies.py`.
  Each sign-in method is its own service ({% if cookiecutter.__password %}`PasswordLoginService`{% endif %}{% if cookiecutter.__password and cookiecutter.__google %}, {% endif %}{% if cookiecutter.__google %}`GoogleLoginService`{% endif %})
  and router beside `routes.py`; it ends in `AuthService.sign_in(user)`, which issues the tokens.
  Sessions (`/auth/refresh`, `/auth/logout`, `/auth/me`) don't depend on the method.
- **Roles:** `user` < `user_admin` (only resources granted via `resource_grants`) < `admin` (everything).
  Gate a route that changes one resource with
  `Depends(require_resource_access(RESOURCE_TYPE, "<path param>"))`, where `RESOURCE_TYPE` is a
  constant in the module's domain (e.g. groups' `"group"`); gate admin-only routes with
  `AdminUserDep`. Role and grant rules live in `AuthorizationService`; services that take an
  `actor` check permissions themselves.
- **Group-shared data** (like `{{ cookiecutter.module_name }}`): the entity extends `GroupOwned`, the
  model `GroupOwnedRecord[Entity]` (with `list_order()`, `to_domain()`, `apply()`), the repository
  `SqlAlchemyGroupScopedRepository`, the service is a `GroupScopedService` provider and the routes
  come from `group_scoped_router(...)`. Members read; writes need the module's permission
  (`domain/permissions.py`, an `enum.StrEnum` added to `KNOWN_PERMISSIONS` in `app/di.py`). Guard
  custom group routes with `Depends(require_group_access(permission))`.
- **Blocking work** (hashing, sync SDKs) runs via `anyio.to_thread.run_sync`.
- **Probes:** `GET /health` is liveness (no dependencies); `GET /ready` checks the database.
- **Config** goes in `shared/config.py` `Settings`, plus a line in `.env.example`. Never commit `.env`.

## Testing

- Unit-test services with fakes from `tests/fakes/<module>.py`; API-test via the `client` fixture,
  which overrides each module's unit of work (`*_uow` providers) with an in-memory one (no real
  DB, ConfigCat or Google).
- Sign users in with the `sign_in` fixture (`sign_in("ada", Role.ADMIN)` → id and auth headers);
  it works whatever the sign-in method.
- New ports need a fake in `tests/fakes/<module>.py`; a new unit of work extends
  `tests.fakes.shared.InMemoryUnitOfWork`.
- A new route must be guarded, or listed in `PUBLIC` / `ANY_SIGNED_IN` in
  `tests/test_endpoint_security.py`, whose sweep fails otherwise.

## Running

- `make dev`: local reload server (needs `make db` for Postgres)
- `make up` / `make down`: full stack in Docker (db → migrate → api on :8000)
- `make migrate`, `make migration m="..."`: Alembic
