.PHONY: fix-check fix lint type-check test check

fix:
	uv run ruff format .
	uv run ruff check --fix .

lint:
	uv run ruff format --check .
	uv run ruff check .

type-check:
	uv run mypy

test:
	uv run pytest

check: lint type-check test

fix-check: fix check
