.PHONY: run watch work migrate migration fake-files fix-check fix lint type-check test check

run: migrate
	uv run uvicorn tidy_desktop.app:app --reload

# Record files from WATCH_FOLDERS into the database as they arrive. Ctrl+C to stop.
watch: migrate
	uv run python -m tidy_desktop.watcher

# Process files waiting in the queue, one at a time. Ctrl+C to stop.
work: migrate
	uv run python -m tidy_desktop.processing_pipeline

# Apply all pending migrations to the database.
migrate:
	uv run alembic upgrade head

# Generate a new migration from model changes: make migration m="add tags table"
migration:
	@test -n "$(m)" || { echo 'Usage: make migration m="add mime_type to files"'; exit 1; }
	uv run alembic revision --autogenerate -m "$(m)"

# Generate a fake Downloads folder for testing: make fake-files count=30
fake-files:
	uv run python -m evals.datasets.fake_downloads --count $(or $(count),150)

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
