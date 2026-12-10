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

### LLM Client

`src/tidy_desktop/llm/` puts Anthropic and a local Ollama model behind one `LLMClient` interface.
Every call logs tokens, cost and latency.

```bash
cp .env.example .env   # set LLM_PROVIDER, plus ANTHROPIC_API_KEY or OLLAMA_MODEL
uv run pytest -m live  # one real call to the configured provider (skipped by default)
```

- `LLM_PROVIDER=anthropic` needs `ANTHROPIC_API_KEY` (or an `ant auth login` profile).
- `LLM_PROVIDER=ollama` needs `ollama serve` running and the model pulled (`ollama pull gemma4:e4b`).
- Prices live in `llm/pricing.py`.

### Migrations

The SQLAlchemy models (`src/tidy_desktop/<feature>/models.py`) are the source of truth for the schema.
Alembic diffs them against the database and writes migrations to `migrations/versions/`.

1. Edit the model.
2. Run `make migration m="add mime_type to files"` and review the generated file.
3. Run `make migrate` to apply it (`make run` does this too).
