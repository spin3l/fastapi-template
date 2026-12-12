# FastAPI Template

[Cookiecutter](https://cookiecutter.readthedocs.io) template for FastAPI services with a hexagonal
architecture. A generated project comes with:

- **Auth:** email/password, Google OAuth or both. JWT access tokens and an HttpOnly refresh
  cookie, rate-limited logins and sign-ups, logout from every device.
- **Roles and groups:** `user` / `user_admin` / `admin` roles, per-resource grants, groups with
  their own admins, members, permissions and group roles.
- **An example module** of data shared within a group (e.g. `orders`), built on a generic
  group-scoped repository, service and router, so a new one takes a few files.
- **ConfigCat feature flags** to hide routers until they're switched on.
- **Async SQLAlchemy + Alembic** on Postgres, with keyset (cursor) pagination.
- **Docker:** a multi-stage image and a Compose stack (Postgres → migrations → API).
- **Strict checks:** ruff, mypy (strict), import-linter contracts for the layers, pytest, all
  wired into pre-commit, plus a Claude Code hook that enforces the architecture on every edit.
- **Short imports:** every `__init__.py` is generated and re-exports its package's modules, so
  code imports `from app.auth.domain import User`.

## Requirements

| Tool | Why | Install |
| ---- | --- | ------- |
| [uv](https://docs.astral.sh/uv/) | Runs cookiecutter, installs Python 3.13 and the dependencies | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| [Docker](https://docs.docker.com/get-docker/) with Compose v2 | Postgres for local development, and the full stack | Docker Desktop, or Docker Engine + the compose plugin |
| `make` | Every project command is a make target | Preinstalled on macOS (Xcode tools) and most Linux distributions |
| `git` | The pre-commit hook needs a repository | |

You don't need Python installed yourself: uv downloads 3.13 when it needs it.

To use the generated project you'll also want:

- A [ConfigCat](https://configcat.com) account (the free plan is enough) for the SDK key. The API
  starts with any key, but every flag then reads as off, which hides the example module (404).
- For Google sign-in, a Google Cloud project where you can create an OAuth client ID.

## Usage

```sh
uvx cookiecutter https://github.com/spin3l/fastapi-template
```

The prompts:

| Prompt | Default | What it sets |
| ------ | ------- | ------------ |
| `project_name` | `My Service` | Human-readable name (README, OpenAPI title) |
| `project_slug` | from the name (`my-service`) | Directory, package and Docker names; the database is its snake_case form |
| `project_description` | | One line for the README and `pyproject.toml` |
| `module_name` | `items` | The example module, plural snake_case (`orders`) |
| `entity_name` | `module_name` minus a trailing `s` | Its entity, singular snake_case (`order`) |
| `auth_method` | `password` | How users sign in: `password`, `google` or `both` |

Skip the prompts with `--no-input` and `key=value` pairs:

```sh
uvx cookiecutter https://github.com/spin3l/fastapi-template --no-input \
  "project_name=Order Hub" module_name=orders entity_name=order auth_method=both
```

Generating also writes a `.env` from `.env.example` with a random `JWT_SECRET`, and every
package's `__init__.py`. Then:

```sh
cd <project-slug>
git init && uv sync && make hooks
# set CONFIGCAT_SDK (and GOOGLE_* for Google sign-in) in .env
make db && make migrate && make dev   # http://localhost:8000/docs
```

Or run it all in Docker with `make up`. The generated `README.md` covers the rest: configuration,
the API, roles and groups, adding a module, and every command.

## Developing the template

```sh
uv sync          # cookiecutter and pre-commit for this repo
make hooks       # pre-commit for the template repo itself
make generate    # render a project next to this repo, answering the prompts
make test-template
```

`make test-template` renders the template with four answer sets (defaults, `Feature Flags` /
`grades`, multi-word names with both sign-in methods, `books` with Google only), checks that no
Jinja is left unrendered, then runs `uv lock --check`, `ruff format --check` and `make check` in
each project. Output goes to `.generated/` (gitignored); `make clean` removes it. Run it after
every change.

- `{{cookiecutter.project_slug}}/` is the project, as Jinja templates. `CLAUDE.md` at the root
  lists the rules for editing it (escaping, name-independent formatting and import order).
- `hooks/pre_gen_project.py` validates the answers; `hooks/post_gen_project.py` drops the files of
  the sign-in method not chosen, writes `.env` and generates the `__init__.py` files.
