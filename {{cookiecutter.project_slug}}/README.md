# {{ cookiecutter.project_name }}

{{ cookiecutter.project_description }}

FastAPI, async SQLAlchemy on Postgres and dependency-injector, organized as a hexagonal
architecture. Python 3.13, managed with [uv](https://docs.astral.sh/uv/).

## Requirements

| Tool | Why |
| ---- | --- |
| [uv](https://docs.astral.sh/uv/) | Installs Python 3.13 and the dependencies, runs every tool |
| [Docker](https://docs.docker.com/get-docker/) with Compose v2 | Postgres for local development (`make db`), or the whole stack (`make up`) |
| `make` | The commands below |
| `git` | The pre-commit hook (`make hooks`) |

Plus a [ConfigCat](https://configcat.com) SDK key for feature flags{% if cookiecutter.__google %}, and a Google OAuth client ID for sign-in{% endif %} (see [Configuration](#configuration)).

## Quick start

Locally, with only Postgres in Docker (reloads on every change):

```sh
uv sync                # Python 3.13 + dependencies into .venv
make hooks             # install the git pre-commit hook
cp -n .env.example .env   # already done if the project was just generated
# set CONFIGCAT_SDK{% if cookiecutter.__google %} and GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET{% endif %} in .env
make db                # Postgres 17 on localhost:5432
make migrate           # apply the Alembic migrations
make dev               # http://localhost:8000/docs
```

Or everything in Docker (Postgres → migrations → API on :8000, JSON logs):

```sh
make up                # build the image and start the stack; waits until the API is healthy
make down              # stop it (the database volume is kept)
```

Compose reads the same `.env`, but points `DATABASE_URL` at its own `db` service.

Then make yourself an admin: sign in once, and run `make admin email=you@example.com`
(in Docker: `docker compose run --rm api python -m app.auth.infrastructure.cli make-admin you@example.com`).

## Configuration

Settings come from the environment or `.env` (see `.env.example` and `app/shared/config.py`).
The API refuses to start if a required one is missing or invalid.

| Variable | Default | What it does |
| -------- | ------- | ------------ |
| `JWT_SECRET` | required | Signs the tokens. At least 32 bytes (`openssl rand -hex 32`); generated into `.env` when the project is created |
| `JWT_ACCESS_TOKEN_TTL_MINUTES` | `30` | Lifetime of an access token |
| `JWT_REFRESH_TOKEN_TTL_MINUTES` | `43200` (30 days) | Lifetime of the refresh cookie |
| `CONFIGCAT_SDK` | required | ConfigCat SDK key |
| `CONFIGCAT_POLL_INTERVAL_SECONDS` | `300` | How often flags are refreshed |
| `DATABASE_URL` | local Postgres | SQLAlchemy URL (`postgresql+asyncpg://...`) |
| `LOG_LEVEL` | `INFO` | Root log level |
| `LOG_FORMAT` | `console` | `console` for local dev, `json` for log collectors (Docker sets it) |
| `CORS_ORIGINS` | `[]` | JSON list of allowed browser origins; empty disables CORS |
| `DOCS_ENABLED` | `false` | Serve `/docs`, `/redoc` and `/openapi.json` (`.env.example` turns it on) |
| `READY_TIMEOUT_SECONDS` | `2` | How long `GET /ready` waits for the database |
{% if cookiecutter.__password %}
| `AUTH_LOGIN_LIMIT` / `AUTH_LOGIN_WINDOW` | `5` / 15 min | Failed logins per email per window |
| `AUTH_SIGNUP_LIMIT` / `AUTH_SIGNUP_WINDOW` | `30` / 1 h | Sign-ups per window, app-wide |
{% endif %}
{% if cookiecutter.__google %}
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | required | The OAuth client (below) |
| `GOOGLE_REDIRECT_URI` | `http://localhost:8000/auth/google/callback` | Must match a redirect URI of the client |
{% endif %}

### Feature flags (ConfigCat)

In ConfigCat, create a boolean flag with the key `is{{ cookiecutter.__module_class }}Enabled` and
turn it on, then put the environment's SDK key in `CONFIGCAT_SDK`. Until then the
`{{ cookiecutter.module_name }}` routes answer 404. Flags are listed in
`app/features/domain/constants.py`; gate a router with
`dependencies=[Depends(require_feature(Features.X))]`.
{% if cookiecutter.__google %}

### Google sign-in

1. In Google Cloud Console → APIs & Services → Credentials, create an **OAuth client ID** of type
   *Web application*.
2. Add `http://localhost:8000/auth/google/callback` as an authorized redirect URI (and your
   deployed URL's, with `GOOGLE_REDIRECT_URI` set to it).
3. Set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in `.env`.
{% endif %}

`GET /health` (liveness, no dependencies) and `GET /ready` (checks the database, 503 when it's down)
are meant for container and load-balancer probes.

## API

With `DOCS_ENABLED=true`, everything below is browsable at http://localhost:8000/docs.

### Auth

Signing in returns a short-lived JWT access token and sets a long-lived `refresh_token` cookie
(HttpOnly, SameSite=Strict). Send the token as `Authorization: Bearer <token>`.

{% if cookiecutter.__password %}
- `POST /auth/register`: create a user with email + password
- `POST /auth/login`: OAuth2 password form (`username` = email)
{% endif %}
{% if cookiecutter.__google %}
- `GET /auth/google/login` → Google consent screen → `GET /auth/google/callback`. The first
  sign-in creates the user, or links an existing one with the same verified email.
{% endif %}
- `POST /auth/refresh`: a new access token (and cookie) for the refresh cookie
- `POST /auth/logout`: revokes every token of the user, on every device, and clears the cookie
- `GET /auth/me`: the current user
{% if cookiecutter.__password %}

Failed logins are limited per email and sign-ups app-wide; past the limit the API answers 429
with `Retry-After`.
{% endif %}

For example:

```sh
{% if cookiecutter.__password %}
curl -X POST localhost:8000/auth/register -H 'Content-Type: application/json' \
  -d '{"email": "ada@example.com", "password": "a-long-password", "fullName": "Ada"}'
token=$(curl -s -X POST localhost:8000/auth/login \
  -d 'username=ada@example.com&password=a-long-password' | jq -r .access_token)   # needs jq
{% else %}
# Open http://localhost:8000/auth/google/login in a browser; the callback answers with
# {"access_token": ...} and sets the refresh cookie.
token=<access_token>
{% endif %}
curl localhost:8000/auth/me -H "Authorization: Bearer $token"
```

### Roles

| Role         | Can do                                          |
| ------------ | ----------------------------------------------- |
| `user`       | Default for new sign-ups                        |
| `user_admin` | Manage only the resources an admin granted them |
| `admin`      | Manage everything, including roles and grants   |

Admin-only endpoints:

- `PATCH /users/{id}/role` with `{"role": "user_admin"}`. Admins can't change their own role, and
  leaving `user_admin` drops the user's grants.
- `GET /users/{id}/grants`, `POST /users/{id}/grants` with `{"resourceType": "...", "resourceId": "..."}`
  (target must be a `user_admin`), `DELETE /users/{id}/grants/{resourceType}/{resourceId}`

### Groups

Admins create groups (`POST /groups/`) and pick group admins
(`POST /groups/{id}/admins` with `{"userId": ...}`), who become `user_admin`s managing just
those groups. Group admins add members by email (`POST /groups/{id}/members`; the user must have
signed in once), give them permissions (`PUT .../members/{userId}/permissions`) or a group role
bundling some (`POST /groups/{id}/roles`, `PUT .../members/{userId}/role`). `GET /groups/mine`
lists the caller's groups with what they may do in each.

### {{ cookiecutter.__module_title }}

The example module: data shared within a group, built on the group-scoped kit
(`app/groups/domain/group_owned.py`, `app/groups/infrastructure/scoped/`).

- `GET/POST /groups/{id}/{{ cookiecutter.module_name }}/`, `GET .../page`, `POST .../bulk-delete`,
  `GET/PUT/DELETE .../{entityId}`
- Members read; writing needs the `{{ cookiecutter.module_name }}.write` permission (admins and
  the group's admins always pass).
- Hidden (404) unless its feature flag is on.

Lists are cursor-paginated: `?limit=` and `?cursor=` in, `{data, pagination}` out. Pass a
page's `pagination.nextCursor` (or `prevCursor`) as `cursor` to move between pages.

## Development

### Commands

| Command | What it does |
| ------- | ------------ |
| `make dev` | Run the API with reload (needs `make db`) |
| `make test` | Run the test suite (no database or network needed) |
| `make lint` | Re-exports check, ruff, import-linter (layer contracts) |
| `make format` | Ruff format + autofix |
| `make typecheck` | mypy (strict) |
| `make check` | lint + typecheck + test: run before calling a change done |
| `make inits` | Regenerate every package's `__init__.py` |
| `make hooks` | Install the pre-commit git hook |
| `make pre-commit` | Run every pre-commit hook on all files |
| `make migrate` | Apply Alembic migrations |
| `make migration m="message"` | Autogenerate a new migration from the ORM models |
| `make admin email=...` | Give an existing user the admin role |
| `make db` | Start only Postgres (docker compose) |
| `make up` / `make down` | Start / stop the full Docker stack |

The pre-commit hook runs the same checks as `make check` plus file hygiene (trailing whitespace,
no `.env`, no private keys). Fix what it reports rather than committing with `--no-verify`.

### Layout

Each feature module (`auth`, `features`, `groups`, `{{ cookiecutter.module_name }}`) is split into three layers.
Dependencies only point inwards, and `make lint` enforces it.

```
app/
  main.py              # create_app() factory: middleware, routers, error handlers
  di.py                # composition root: plugs every module's container into one
  tables.py            # imports every orm.py, so Alembic sees every table
  shared/              # settings, logging, DomainError, pagination, base repositories, ...
  alembic/             # migrations
  <module>/
    domain/            # entities, value objects, domain errors (no frameworks)
    application/
      ports/           # interfaces the core needs (repositories, providers)
      service.py       # use cases
    infrastructure/
      di.py            # the module's container: picks its adapters
      http/            # driving adapter: routes, request/response schemas, FastAPI deps
      persistence/     # driven adapters: SQLAlchemy ORM, repositories, unit of work
tests/
  fakes/               # in-memory adapters, so tests need no database
scripts/
  reexports.py         # writes every __init__.py
```

`CLAUDE.md` holds the full set of architecture rules (for people and for Claude Code alike).

### Imports and `__init__.py`

Every package's `__init__.py` is generated by `scripts/reexports.py` and re-exports the public
names of the modules in it, so you import from the package:

```python
from app.auth.domain import Role, User  # not app.auth.domain.user
from app.shared.infrastructure.persistence import Base, IdMixin
```

- Don't edit an `__init__.py`; run `make inits` after adding, renaming or deleting a module.
  `make lint` and the pre-commit hook fail while one is out of date.
- A module exports its classes, functions, constants and type aliases. Give it an `__all__` to
  choose instead. Lowercase variables (`router`, `logger`) are only exported when listed there.
- Two modules of one package can't export the same name; the script says which to rename.
- Inside a package, import a sibling module relatively (`from .orm import UserModel`), and a
  package above you by its full module path (`from app.auth.infrastructure.di import
  AuthContainer`): going through your own package's `__init__.py` is a circular import.
- What's generated is set in `pyproject.toml` under `[tool.reexports]`.

### Adding a module

The quickest route is copying `app/{{ cookiecutter.module_name }}/` (group-shared data) and renaming:

1. `domain/`: the entity (a dataclass extending `GroupOwned`), its exceptions and permissions.
2. `application/ports/unit_of_work.py`: the module's unit of work.
3. `infrastructure/`: `persistence/` (ORM model, repository, unit of work), `http/` (schemas,
   routes, errors, dependencies) and `di.py` (the module's container).
4. Wire it in: the container in `app/di.py`, the router and `di.wire(...)` in `app/main.py`,
   error handlers in `app/handlers.py`, the ORM module in `app/tables.py`, and the module in
   the import-linter contracts of `pyproject.toml`.
5. A migration (`make migration m="add widgets"`), a feature flag if you gate it, fakes in
   `tests/fakes/`, tests, then `make inits` and `make check`.

### Testing

`make test` needs no database, ConfigCat or Google: the `client` fixture (`tests/conftest.py`)
swaps each module's unit of work for an in-memory fake, and `sign_in("ada", Role.ADMIN)` gives
a user and its auth headers. Every route must be guarded, or listed as public in
`tests/test_endpoint_security.py`, whose sweep fails otherwise.

### Troubleshooting

- **`make db` fails, port 5432 is taken:** another Postgres is running. Stop it, or change the
  port mapping in `docker-compose.yml` and `DATABASE_URL`.
- **`ValidationError` on start:** a required setting is missing from `.env`, or `JWT_SECRET` is
  shorter than 32 bytes.
- **The {{ cookiecutter.module_name }} routes answer 404:** its ConfigCat flag is off, or
  `CONFIGCAT_SDK` is wrong.
- **`ImportError: cannot import name ... (most likely due to a circular import)`:** a module
  imports from its own package (or one above it) instead of the module path; see
  [Imports](#imports-and-__init__py).
