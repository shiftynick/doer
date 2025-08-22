# Doer

LLM‑orchestrated task automation via XML‑defined flows. The planner (LLM via OpenRouter) outputs a validated XML plan. The engine executes the plan locally with strict safety guards, observability, and deterministic semantics.

## Quick start

- Python 3.11+
- Validate: `python -m doer.cli validate examples/flows/sample_copy.xml`
- Dry-run: `python -m doer.cli run examples/flows/sample_copy.xml --dry-run`
- Run: `python -m doer.cli run examples/flows/sample_copy.xml`

### Examples included

- `examples/flows/sample_foreach_todo.xml` (local JSON todo store)
- `examples/flows/sample_parallel.xml` (parallel + foreach)
- `examples/flows/sample_llm_summarize.xml` (requires `OPENROUTER_API_KEY`)
- `examples/flows/sample_chunk_llm.xml` (chunk + summarize + append)
- `examples/flows/sample_error_capture.xml` (on_error with capture_error_to)

## Planner

Generate a flow from a task (requires `OPENROUTER_API_KEY`):
```bash
python -m doer.cli plan "Summarize all .md files under ./docs into .summary.md" --model openai/gpt-5-mini --temperature 0.1 --max-tokens 1200 --out planned.xml
python -m doer.cli validate planned.xml
python -m doer.cli run planned.xml
```

## Validation

- Structural validation is built-in. To also validate against the XSD (if `xmlschema` is installed and XSD file present):
```bash
python -m doer.cli validate planned.xml --strict-xsd
```

## Configuration

- The CLI can load config from `doer.yaml`/`doer.yml`/`doer.json` or a path via `--config`. Example YAML:
```yaml
model: openai/gpt-5-mini
planner:
  max_repair_attempts: 2
engine:
  max_concurrency: 4
  default_retry: 1
  default_timeout_ms: 30000
sandbox:
  allowed_dirs:
    - /Users/shifty/Code
  max_bytes_read: 10485760
  max_bytes_write: 10485760
```

## Logging & artifacts

- To enable event logging to a run directory and write dry-run summary:
```bash
python -m doer.cli run examples/flows/sample_copy.xml --dry-run --artifacts-dir .doer/runs
# See .doer/runs/<run_id>/dry_run_summary.txt for a concise summary (includes rough LLM token and cost estimates)
```
- When using `--dry-run` with `--artifacts-dir`, the engine writes a `dry_run_plan.json` alongside events for audit.

## Editor & linters

- VS Code: `.vscode/settings.json` sets rulers at 140 columns.
- Linters/formatters: `pyproject.toml` and `.flake8` set line length to 140 for black/ruff/flake8.

## Environment variables

- To use a `.env` file: create `.env` in your working directory, e.g.:
```
OPENROUTER_API_KEY="sk-..."
OPENROUTER_REFERER="https://your.app.domain"
OPENROUTER_TITLE="Doer"
DOER_ALLOWED_DIRS="/Users/shifty/Code"
# Default max concurrency for parallel/foreach (overridable via CLI)
# DOER_MAX_CONCURRENCY="4"
# Default retries/timeouts when not specified per step
# DOER_DEFAULT_RETRY="0"
# DOER_DEFAULT_TIMEOUT_MS="0"
# Per-run byte quotas (0 or unset = unlimited)
# DOER_MAX_BYTES_READ="10485760"
# DOER_MAX_BYTES_WRITE="10485760"
```

- Override path: `python -m doer.cli run <flow.xml> --env-file /path/to/.env`
- Disable auto-loading: add `--no-env`.
- Allow `.env` to override existing env: add `--override-env`.

Set `DOER_ALLOWED_DIRS` to restrict filesystem access (defaults to current working directory).

## DoerFlow v1 overview

Minimal structure:
```xml
<flow version="1.0" name="...">
  <variables> <var name="x" value="..."/> </variables>
  <steps>
    <step id="..." name="...">
      <action>files.read</action>
      <params>...</params>
      <assign var="text" from="result.text"/>
    </step>
    <foreach items="${list}" as="item" mode="serial|parallel"> ... </foreach>
    <parallel max_concurrency="N"> ... </parallel>
    <if test="..."><then>...</then><else>...</else></if>
    <switch expr="..."><case value="A">...</case><default>...</default></switch>
  </steps>
</flow>
```

Policies on `<step>`:
- `retry`: number of retry attempts on error (defaults can be set globally)
- `timeout_ms`: max time for the action call (defaults can be set globally)
- `on_error`: `fail` (default), `continue`, or `skip`
- `capture_error_to`: variable to store the error string if continuing/skipping

## Action catalog (v1)

- Files
  - `files.glob(dir, include, exclude?) -> { paths }`
  - `files.read(path, encoding?="utf-8", max_bytes?) -> { text | bytes }`
  - `files.write(path, text?|bytes?, mode?="overwrite", create_parents?=true) -> { written_bytes }`
  - `files.copy(src, dst, overwrite?=false) -> { ok }`
  - `files.move(src, dst, overwrite?=false) -> { ok }`
  - `files.delete(path) -> { ok }`
  - `files.mkdir(path, parents?=true, exist_ok?=true) -> { ok }`
- Text & Looping
  - `text.split(text, by, max_chunks?) -> { chunks }`
  - `loop.chunk_files(paths, chunk_size, overlap?, encoding?, max_bytes?) -> { chunks: [{ path, index, start, end, text }] }`
- LLM
  - `llm.generate(model, system?, prompt, temperature?=0.2, max_tokens?=800) -> { text, usage? }`
- Todo (local JSON)
  - `todo.create_list`, `todo.add_item`, `todo.update_item`, `todo.complete_item`, `todo.delete_item`, `todo.list_items`

## CLI overview

### Validate
```bash
python -m doer.cli validate <flow.xml> [--strict-xsd] [--config doer.yaml] [--no-config] [--env-file .env] [--no-env] [--override-env]
```

### Run
```bash
python -m doer.cli run <flow.xml> \
  [--dry-run] [--resume] [--strict-xsd] \
  [--artifacts-dir .doer/runs] \
  [--max-concurrency 4] [--default-retry 0] [--default-timeout-ms 0] \
  [--config doer.yaml] [--no-config] [--env-file .env] [--no-env] [--override-env]
```

When `--artifacts-dir` is set, the engine writes:
- `events.jsonl` (structured run events)
- `dry_run_plan.json` (when `--dry-run`)
- `dry_run_summary.txt` (when `--dry-run`; includes rough token/cost estimates)
- `checkpoints.json` (completed step keys for resume)

Resume: use `--resume` to reuse the latest run directory and continue from `checkpoints.json`.

### Plan (OpenRouter; requires `OPENROUTER_API_KEY`)
```bash
python -m doer.cli plan "Summarize all .md files under ./docs into .summary.md" \
  --model openai/gpt-5-mini --temperature 0.1 --max-tokens 1200 \
  --out planned.xml [--config doer.yaml] [--no-config]
```

## Observability

- `events.jsonl` captures `run_start`, `step_start`, `step_end`, `run_end` with timestamps, durations, and error summaries.
- Use the events viewer:
```bash
python -m doer.cli events --artifacts-dir .doer/runs
```

## HTTP API

Start the API server (FastAPI):

```bash
uvicorn doer.server.main:app --reload
```

Environment (commonly used):

- `DOER_ARTIFACTS_DIR` (default `.doer/runs`)
- `DOER_ALLOWED_DIRS` (comma-separated absolute paths; defaults to current working directory)
- `DOER_MAX_CONCURRENCY`, `DOER_DEFAULT_RETRY`, `DOER_DEFAULT_TIMEOUT_MS`
- `DOER_API_AUTH_TOKEN` (optional bearer token; if set, clients must send `Authorization: Bearer <token>`)

Quick endpoints:

```bash
# Plan (requires OPENROUTER_API_KEY)
curl -s localhost:8000/api/plan -H 'Content-Type: application/json' \
  -d '{"task":"copy a file","model":"openai/gpt-5-mini"}'

# Validate XML
curl -s localhost:8000/api/validate -H 'Content-Type: application/json' \
  -d '{"xml":"<flow version=\"1.0\" name=\"x\"><steps/></flow>"}'

# Run (dry-run)
curl -s localhost:8000/api/run -H 'Content-Type: application/json' \
  -d '{"xml":"<flow version=\"1.0\" name=\"x\"><steps/></flow>","dry_run":true}'

# List runs
curl -s localhost:8000/api/runs | jq .

# Stream events (SSE)
curl -N localhost:8000/api/runs/<run_id>/events
```

## Web UI (experimental)

A minimal React + Vite UI is scaffolded under `ui/`.

Dev server:

```bash
cd ui
npm install
npm run dev
```

By default the UI expects the API at `http://localhost:8000`. To change, set `VITE_API_BASE` before `npm run dev`, e.g.:

```bash
VITE_API_BASE=http://localhost:9000 npm run dev
```

## Safety & sandboxing

- Paths must resolve under `DOER_ALLOWED_DIRS` (defaults to current working directory if unset)
- Per‑run quotas enforce read/write byte limits
- Atomic writes: temp file + rename to reduce partial writes

## Development

- Run tests:
```bash
python -m unittest -q
```
- Linters/formatters: configured for line length 140 (Ruff, Black, Flake8)
- CI: GitHub Actions runs ruff, black check, and tests on pushes/PRs

## Roadmap (high‑level)

- More actions (text search/replace, archives, optional network with allowlist)
- Enhanced expression language and schema‑aware planner hints
- Optional HTTP API and TUI for live events

## License

MIT (see `pyproject.toml` classifiers)
