# {{ cookiecutter.project_name }}

{{ cookiecutter.project_description }}

## Setup

```sh
cp .env.example .env   # fill in CONFIGCAT_SDK{% if cookiecutter.__google %}, GOOGLE_*{% endif %} (JWT_SECRET is generated)
uv sync
make hooks             # install the git pre-commit hook
make db                # Postgres in Docker on :5432
make migrate
make dev               # http://localhost:8000/docs
```

Or run everything in Docker with `make up` (Postgres → migrations → API on :8000), and stop it with `make down`.

## Auth

Signing in returns a short-lived JWT access token and sets a long-lived `refresh_token` cookie
(HttpOnly, SameSite=Strict).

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
- `GET /auth/me`: current user (send `Authorization: Bearer <token>`)
{% if cookiecutter.__password %}

Failed logins are limited per email (5 per 15 minutes) and sign-ups app-wide (30 per hour); past
the limit the API answers 429 with `Retry-After`. Tune with `AUTH_LOGIN_*` / `AUTH_SIGNUP_*`.
{% endif %}
{% if cookiecutter.__google %}

To enable Google sign-in, create an **OAuth client ID** (type *Web application*) in
Google Cloud Console → APIs & Services → Credentials. Add
`http://localhost:8000/auth/google/callback` as an authorized redirect URI, then set
`GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in `.env`.
{% endif %}

Protect any route with `CurrentUserDep` from `app/auth/infrastructure/http/dependencies.py`.

## Roles

| Role         | Can do                                                                  |
| ------------ | ----------------------------------------------------------------------- |
| `user`       | Default for new sign-ups                                                |
| `user_admin` | Manage only the resources an admin granted them                        |
| `admin`      | Manage everything, including roles and grants                           |

Bootstrap the first admin after their first sign-in: `make admin email=you@example.com`
(in Docker: `docker compose run --rm api python -m app.auth.infrastructure.cli make-admin you@example.com`).

Admin-only endpoints:

- `PATCH /users/{id}/role` with `{"role": "user_admin"}`. Admins can't change their own role, and
  leaving `user_admin` drops the user's grants.
- `GET /users/{id}/grants`, `POST /users/{id}/grants` with `{"resourceType": "...", "resourceId": "..."}`
  (target must be a `user_admin`), `DELETE /users/{id}/grants/{resourceType}/{resourceId}`

Protect a route that changes one resource with
`dependencies=[Depends(require_resource_access(RESOURCE_TYPE, "<path param>"))]`
(groups do this), or an admin-only route with `AdminUserDep`.

## Groups

Admins create groups (`POST /groups/`) and pick group admins
(`POST /groups/{id}/admins` with `{"userId": ...}`), who become `user_admin`s managing just
those groups. Group admins add members by email (`POST /groups/{id}/members`; the user must have
signed in once), give them permissions (`PUT .../members/{userId}/permissions`) or a group role
bundling some (`POST /groups/{id}/roles`, `PUT .../members/{userId}/role`). `GET /groups/mine`
lists the caller's groups with what they may do in each.

Data shared by a group builds on the group-scoped kit (`app/groups/domain/group_owned.py`,
`app/groups/infrastructure/scoped/`). The example module, `{{ cookiecutter.module_name }}`, is one:

- `GET/POST /groups/{id}/{{ cookiecutter.module_name }}/`, `GET .../page`, `POST .../bulk-delete`,
  `GET/PUT/DELETE .../{entityId}`
- Members read; writing needs the `{{ cookiecutter.module_name }}.write` permission (admins and
  the group's admins always pass).
- Hidden (404) unless its feature flag is on in ConfigCat.

## Configuration

Settings come from the environment or `.env` (see `.env.example` and `app/shared/config.py`).

| Variable        | Default   | What it does                                                    |
| --------------- | --------- | --------------------------------------------------------------- |
| `LOG_LEVEL`     | `INFO`    | Root log level                                                  |
| `LOG_FORMAT`    | `console` | `console` for local dev, `json` for log collectors (Docker sets it) |
| `CORS_ORIGINS`  | `[]`      | JSON list of allowed browser origins; empty disables CORS       |
| `DOCS_ENABLED`  | `false`   | Serve `/docs`, `/redoc` and `/openapi.json` (`.env.example` turns it on) |
| `JWT_SECRET`    | required  | At least 32 bytes (`openssl rand -hex 32`); the API won't start with less |

`GET /health` (liveness, no dependencies) and `GET /ready` (checks the database, 503 when it's down)
are meant for container and load-balancer probes.

## Commands

| Command          | What it does                                  |
| ---------------- | --------------------------------------------- |
| `make dev`       | Run the API with reload                       |
| `make test`      | Run the test suite                            |
| `make lint`      | Ruff + import-linter (layer contracts)        |
| `make typecheck` | mypy (strict)                                 |
| `make check`     | All of the above                              |
| `make hooks`     | Install the pre-commit git hook               |
| `make pre-commit`| Run every pre-commit hook on all files        |
| `make migrate`   | Apply Alembic migrations                      |
| `make migration m="message"` | Autogenerate a new migration      |
| `make admin email=...` | Give an existing user the admin role     |
| `make db`        | Start only Postgres (docker compose)          |
| `make up` / `make down` | Start / stop the full Docker stack     |

## Layout

Each feature module (`auth`, `features`, `groups`, `{{ cookiecutter.module_name }}`) is split into three layers.
Dependencies only point inwards, and `make lint` enforces it.

```
<module>/
  domain/            # entities, value objects, domain errors (no frameworks)
  application/
    ports/           # interfaces the core needs (repositories, providers)
    service.py       # use cases
  infrastructure/
    di.py            # the module's container: picks its adapters
    http/            # driving adapter: routes, request/response schemas, FastAPI deps
    persistence/     # driven adapters: SQLAlchemy ORM, repositories, unit of work
```

- `app/di.py` is the composition root: it plugs each module's container into one and connects them.
- `app/main.py` builds the FastAPI app (`create_app` factory).
- `app/shared/` holds what every module builds on: settings, logging, `DomainError`, cursor
  pagination, the base unit of work, generic SQLAlchemy repositories, column mixins and the
  shared HTTP schemas and error format.
