# tidy-desktop

Messy Downloads or Desktop directories get understood and tidied by a private AI. Ask it anything
about your files, and accept its cleanup suggestions only when you want to.

## Development

Requires [uv](https://docs.astral.sh/uv/).

```bash
uv sync       # install Python and dependencies
make run      # start the API at http://127.0.0.1:8000
make check    # lint, type-check and test (same as CI)
make fix      # auto-format and fix lint issues
```

Interactive API docs (Swagger UI) are at http://127.0.0.1:8000/docs while the server runs.
