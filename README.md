<p align="center">
  <img src="docs/assets/banner.svg" alt="tidy-desktop: private, local AI that turns a messy Downloads folder into an organized library you can ask questions about" width="100%">
</p>

# tidy-desktop

Downloads and Desktop folders turn into junk drawers: a receipt next to a boarding pass, three
copies of the same invoice, a scanned contract called `IMG_4821.jpg`. Finding anything means
opening files one by one, and cleaning up is the chore nobody gets to.

tidy-desktop hands that mess to a private AI. It watches your messy source folders, reads every
file the moment it lands and works out what it is. Then it does two things for you. It answers
questions about your files, like "where's my lease?". And it organizes them into a clean library
on a separate drive or folder you choose: sorted into a folder structure by category, every file
given a meaningful name, nothing moved until you approve it. On the roadmap, Google Drive joins
in as another source, as files the chat can fetch through an MCP server, and as an optional
backup of the library.

Under the hood, a watchdog watcher debounces file events and spots duplicates by hash. A
SQLite-backed job queue with atomic claims, heartbeats and backoff retries lets parallel workers
share the load: each file is processed once, and a crashed worker's files are picked up again. Each
file then runs through a pipeline of pluggable stages, starting with PDF text extraction. Model
calls go through one client for Claude or a local Ollama model, with token, cost and latency
logging and Langfuse tracing. Next come OCR and AI classification, hybrid search over vector
embeddings, a RAG chat that cites its files, an agent that plans tidy-ups for your approval, and an
MCP server for Claude Desktop and Cursor.

Built with Python 3.12, FastAPI, SQLAlchemy, Alembic, SQLite, watchdog, pypdf, Langfuse and uv,
with Ruff, mypy and pytest in CI.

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

### File Watcher

`src/tidy_desktop/watcher/` watches the folders in `WATCH_FOLDERS` (e.g., Downloads, Desktop) and saves them in the `files` table: path, watched folder, SHA-256 hash, size and file type. Saving or copying a file often fires several events in a row (created, modified, modified...). The watcher waits until the file has had no new events for `WATCH_DEBOUNCE_SECONDS`, then processes it once. A file whose content is already stored under another path is saved with status `duplicate`.

```bash
make fake-files
WATCH_FOLDERS='["./fake_downloads"]' make watch   # Ctrl+C to stop
```

### Processing Pipeline

Every file the watcher records goes through a pipeline of stages that turns it into something the
AI can search and reason about.

```
                        ┌─▶ file 1 ─▶ worker 1 ─▶ stage 1 ─▶ stage 2 ─▶ ... ─┐
watcher ─▶ files (new) ─┤                                                    ├─▶ files (processed)
                ▲       └─▶ file 2 ─▶ worker 2 ─▶ stage 1 ─▶ stage 2 ─▶ ... ─┘
                │                       │ on error
                └─ retry after backoff ─┘
```

```bash
make watch   # terminal 1: record files as they arrive
make work    # terminal 2: process them
make work    # terminal 3+: more workers, optional
```

#### Job Queue

The SQLite `files` table also acts as the queue, tuned with the `WORKER_*` settings in
`.env.example`.

- Each file goes to exactly one worker.
- Crashed workers' files are picked up again.
- Failures retry with exponential backoff, up to a limit.

#### Worker

Each `make work` starts one worker. Need more throughput? Start another.

- Claims the next file and runs it through the pipeline stages.
- Renews its claim on a heartbeat while the stages run.
- Marks the file processed, or hands it back for a retry.

#### Pipeline Stages

Stages run in order, and each one can read what the earlier ones found.

1. `extract_text`: pulls the text out of PDFs.
2. `ocr`: reads the text in images and scanned PDFs, with Tesseract (`brew install tesseract`).
3. `exif`: reads when, where and with what camera a photo was taken.
4. `image_caption`: Describes what images and scanned PDFs show using a vision model (local Ollama models or Anthropic). This is helpful for non-textual images.

### Migrations

The SQLAlchemy models (`src/tidy_desktop/<feature>/models.py`) are the source of truth for the schema.
Alembic diffs them against the database and writes migrations to `migrations/versions/`.

1. Edit the model.
2. Run `make migration m="add mime_type to files"` and review the generated file.
3. Run `make migrate` to apply it (`make run` does this too).

### Fake test files

`evals/datasets/fake_downloads/` fills a folder with fake receipts, invoices, bills, bank statements, payslips,
boarding passes, hotel and car bookings, event tickets, Word files, spreadsheets, slide decks,
resumes, ID scans, tax forms, contracts, calendar invites, contact cards, screenshots, photos, nested folders, archives, half-finished downloads and duplicates, so
the explorer has something to classify. Each category lists only the formats it really shows up in
(a receipt can be a PDF, a screenshot, a photo or an email). The right answer for
every file goes in a manifest next to the folder: its category, and the text, EXIF and captions
an extractor should find. Some text PDFs also get a scanned, image-only twin.

```bash
make eval-data             # once: 50 real receipts, scans, screenshots and photos from Hugging Face
make fake-files            # 150 items plus the downloaded ones in fake_downloads/
make fake-files count=30
```

The generated files are fake: made-up companies, `example.com` addresses, the 4242 test card, and a
"SAMPLE · TEST DATA" stamp on every document. The real ones come from CORD, RVL-CDIP, Screen2Words
and COCO (licenses in `evals/datasets/public/download.py`) and are never committed.

### Extraction eval

`evals/extraction/` runs each pipeline stage with each engine over those files and scores it
against the manifest: CER and WER for text, field matches for EXIF, and for captions embedding
similarity to human captions plus a search test (recall@k, MRR). It also records latency, tokens
and cost, and writes a markdown report to `evals/extraction/results/`.

```bash
ollama pull gemma4:e4b && ollama pull qwen3-vl:8b-instruct && ollama pull nomic-embed-text
make eval-extraction                                  # free engines only
make eval-extraction engines=tesseract,haiku label=x  # Claude only when named, capped at $0.50
```
