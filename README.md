# tidy-desktop

Messy Downloads or Desktop directories get understood and tidied by a private AI. Ask it anything
about your files, and accept its cleanup suggestions only when you want to.

## Development

Requires [uv](https://docs.astral.sh/uv/).

```bash
uv sync     # install dependencies
make run    # migrate + serve on :8000 (docs at /docs)
make check  # lint, type-check, test (CI)
make fix    # format + autofix
```

### Migrations

The SQLAlchemy models (`src/tidy_desktop/<feature>/models.py`) are the source of truth for the schema.
Alembic diffs them against the database and writes migrations to `migrations/versions/`.

1. Edit the model.
2. Run `make migration m="add mime_type to files"` and review the generated file.
3. Run `make migrate` to apply it (`make run` does this too).
