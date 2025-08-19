## Project Progress (Doer)

### Completed
- **PRD**: `PRD.md` written with objectives, architecture, XML schema, OpenRouter integration, action catalog, execution semantics, milestones, risks.
- **Scaffold & CLI**: `doer/` package; `doer/cli.py` with `validate`, `run`, `plan`, `events` commands.
- **Engine**:
  - Parser: `doer/engine/parser.py` (flow, variables, step/control parsing; supports `capture_error_to`).
  - Validator: `doer/engine/validator.py` (structural + optional strict XSD) and `doer/engine/xml_schema/doerflow-v1.xsd` (includes `switch`).
  - Executor: `doer/engine/executor.py` with `sequence`, `parallel`, `foreach`, `if`, `switch`, retries, timeouts, `on_error`, `capture_error_to`, variable interpolation, sandboxed paths, optional event logging, checkpoints.
  - Context/interpolation/logger: `RunContext`, `${var}` expansion, JSONL run events; per-run byte quotas; default retry/timeout and concurrency overrides.
- **Actions**:
  - Files: `files.glob/read/write/copy/move/delete/mkdir`.
  - Text: `text.split`.
  - Chunking: `loop.chunk_files` with overlap and dry-run summaries.
  - Todo: `todo.create_list/add_item/update_item/complete_item/delete_item/list_items` (local JSON store).
  - LLM: `llm.generate` via OpenRouter (stdlib HTTP, `.env` support for API key and headers).
- **Planner**:
  - OpenRouter client wrapper; planner prompt; `plan_flow()` with XML-only output and auto-repair on validation errors.
  - Action specs provided to planner (`doer/actions/specs.py`).
  - Planner now supports injectable completion function for testing; unit tests added (goldens).
  - CLI flags: `--temperature`, `--max-tokens`; config can override model/attempts.
  - Auto-repair tested: invalid first attempt -> valid second attempt passes validation.
- **Examples**: sample flows under `examples/flows/` and sample data in `examples/data/`.
  - Added `sample_chunk_llm.xml` demonstrating chunk -> LLM summarize -> append writes.
- **DX & Tooling**:
  - Lint/format: Ruff + Black configured (140 cols) with autofix; `.vscode` settings with on-save fixes; tasks/launch for run/plan/validate/tests/events.
  - Test Explorer: unittest discovery configured (with `-t .`); `tests/__init__.py` fixes imports; tests load `.env`.
  - `.gitignore`, `.env` loader in CLI, README updated.
  - CI: GitHub Actions workflow runs ruff, black check, and unit tests on pushes/PRs.
- **Tests**: 28 tests (2 skipped if `xmlschema` unavailable) covering interpolation, parser/validator, executor (files, foreach, if, switch, errors, retry/timeout), quotas, resume, actions, logging, planner, CLI import, and planner goldens.
- **Dry-run UX**: `--dry-run` prints a concise plan (files.* and llm.generate) and records events in `RunContext`.
  - Added estimated token counts and rough cost for `llm.generate`; includes prompt preview and max token settings.
  - When `--artifacts-dir` is set, a `dry_run_plan.json` and `dry_run_summary.txt` are saved per run alongside `events.jsonl`.

### In progress / Near-term
- **Schema & validation**:
  - Tighten XSD and align additional engine checks with schema where needed.
  - Runtime action input validation and normalization (lightweight, no external deps).
- **Planner**:
  - Expand auto-repair heuristics; broaden golden coverage.
  - Configurable temperature/model profiles via config (basic overrides done).
- **Observability**:
  - Human-friendly events viewer (TUI/HTTP) (deferred).
  - Optional TUI/HTTP viewer (deferred).

### Backlog (per PRD)
- **Execution features**:
  - Idempotent write guards (atomic moves are in place).
  - Expression language improvements (conditional/switch, comparisons, JSONPath subset).
  - Concurrency tuning via config; cancellation.
- **Actions**:
  - Text search/replace, archive (zip/tar), optional network actions (domain allowlist).
- **Docs & Examples**:
  - Extended examples and cookbook; planner prompt docs; contribution guide.

### Status metrics
- **Version**: 0.1.0
- **Tests**: 28 total, 2 skipped (strict XSD when `xmlschema` not installed).
- **Default model**: Planner uses `anthropic/claude-3.5-sonnet:beta` (configurable).
- **Env**: `.env` supported; `OPENROUTER_API_KEY` required for live LLM.

### Next suggested steps
- Expand planner golden coverage and schema-aware hints.
- Polish resume UX and checkpoint granularity; optional forced re-run flags.
