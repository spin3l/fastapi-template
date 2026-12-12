.PHONY: dev test lint format inits typecheck check hooks pre-commit migrate migration admin db up down

dev:
	uv run uvicorn app.main:create_app --factory --reload

test:
	uv run pytest

lint:
	uv run python scripts/reexports.py --check
	uv run ruff check .
	uv run lint-imports

format:
	uv run ruff format .
	uv run ruff check --fix .

# Regenerate every package's __init__.py (re-exports its modules' public names).
inits:
	uv run python scripts/reexports.py

typecheck:
	uv run mypy app tests

check: lint typecheck test

hooks:
	uv run pre-commit install

pre-commit:
	uv run pre-commit run --all-files

migrate:
	uv run alembic upgrade head

migration:
	uv run alembic revision --autogenerate -m "$(m)"

admin:
	uv run python -m app.auth.infrastructure.cli make-admin "$(email)"

db:
	docker compose up -d --wait db

up:
	docker compose up -d --build --wait api

down:
	docker compose down
