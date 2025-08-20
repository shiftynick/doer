## Doer HTTP API and Frontend UI Plan

This document provides a deep analysis of the current Doer project and a comprehensive plan to wrap it with a FastAPI HTTP API and build a modern web UI. The goal is to keep the existing engine and planner intact, expose clean service endpoints, and deliver a simple but powerful frontend for planning, running, and observing flows.

### 1) Deep Project Analysis

Overview of current architecture and capabilities based on the repository:

- **Engine (`doer/engine/`)**
  - `parser.py`: Parses DoerFlow XML → internal dict/list representation.
  - `validator.py`: Validates structure and action params; normalizes types/defaults.
  - `executor.py`: Executes control nodes (sequence, parallel, foreach, if, switch) and steps; resolves variables and assigns results.
  - `context.py`: `RunContext` with variables, sandboxed path resolution, per-run quotas, dry-run event recording, checkpointing state.
  - `logger.py`: Appends structured JSON lines to `events.jsonl`.
  - Event semantics include `run_start`, `step_start`, `llm_usage`, `step_end`, `run_end` (and error capturing).

- **Actions (`doer/actions/`)**
  - Filesystem (glob, read, write, copy, move, mkdir, delete), text splitting, chunking, todo list, LLM generation.
  - Registered via `executor.ACTION_REGISTRY` and invoked by `_execute_step`.
  - LLM integration uses OpenRouter (`OPENROUTER_API_KEY` required), with retries and usage surfaced in events.

- **Planner (`doer/planner/`)**
  - `plan.py`: Composes planner prompt using action specs and schema summary; performs auto-repair loops against validator.
  - `openrouter_client.py`: Thin chat-completions client for OpenRouter.
  - Prompts under `doer/prompts/planner/*`.

- **CLI (`doer/cli.py`)**
  - Subcommands: `validate`, `run`, `plan`, `events`.
  - Handles env/config, sets `allowed_dirs`, concurrency defaults, retry/timeout defaults, artifacts directory.
  - When `artifacts_dir` is provided, `executor` writes events to `${artifacts_dir}/${run_id}/events.jsonl` and checkpoints to `${artifacts_dir}/${run_id}/checkpoints.json`.

- **Key runtime features**
  - Dry-run mode produces a JSON `dry_run_plan.json` and a human summary `dry_run_summary.txt` when artifacts are enabled.
  - Resume support via checkpoints (engine will load `checkpoints.json` if present for the same `run_id`).
  - Sandboxed filesystem via `RunContext.resolve_path()` using `DOER_ALLOWED_DIRS` allowlist.
  - Per-run byte quotas for read/write with enforcement.

Implications for an HTTP service:

- We can reuse `parse_flow`, `validate_flow`, `execute_flow`, and `plan_flow` directly in request handlers.
- The HTTP server should control `RunContext` construction, including `allowed_dirs`, defaults, and `artifacts_dir`.
- Streaming of events can be implemented as Server-Sent Events (SSE) by tailing `${artifacts_dir}/${run_id}/events.jsonl`.
- For resume, clients must supply an existing `run_id`; the engine will handle completed step skipping when the run directory contains `checkpoints.json`.

---

### 2) Objectives for API + Frontend

- **Expose** planning, validation, execution, and observability via HTTP.
- **Stream** run events in near-real-time to power the UI.
- **Persist** artifacts and runs under a configurable `artifacts_dir`.
- **Secure** access with configurable API key/JWT and directory sandboxing.
- **Deliver** a minimal but effective React UI for: new run, planner, run list, run detail with live logs, and artifacts view.

---

### 3) API Design (FastAPI)

Base path: `/api` (configurable). All endpoints are JSON unless noted. Times in ISO-8601, sizes in bytes.

Environment and configuration:

- `OPENROUTER_API_KEY` (required for LLM operations)
- `OPENROUTER_BASE`, `OPENROUTER_REFERER`, `OPENROUTER_TITLE` (optional)
- `DOER_ALLOWED_DIRS` (comma-separated absolute paths)
- `DOER_MAX_CONCURRENCY`, `DOER_DEFAULT_RETRY`, `DOER_DEFAULT_TIMEOUT_MS` (optional defaults)
- `DOER_ARTIFACTS_DIR` (default root for runs, e.g., `.doer/runs`)
- `DOER_API_AUTH_TOKEN` (optional, simple bearer auth for the API)

#### 3.1 Data Models (Pydantic)

- PlanRequest: `{ task: str, model?: str, attempts?: int, temperature?: float, max_tokens?: int, name?: str }`
- PlanResponse: `{ xml: str }`
- ValidateRequest: `{ xml: str, strict_xsd?: bool }`
- ValidateResponse: `{ issues: string[] }`
- RunRequest: `{
  xml: string,
  dry_run?: boolean,
  artifacts_dir?: string,           // defaults to env
  allowed_dirs?: string[],          // absolute paths; overrides env if provided
  max_concurrency?: integer,        // default concurrency
  default_retry?: integer,
  default_timeout_ms?: integer,
  max_bytes_read_per_run?: integer|null,
  max_bytes_write_per_run?: integer|null,
  run_id?: string                   // if provided, used for resume/overwrite semantics
}`
- RunResponse: `{ run_id: string, status: 'accepted' }`
- RunSummary: `{
  run_id: string,
  name?: string,
  status: 'running'|'ok'|'error'|'unknown',
  started_at?: string,
  ended_at?: string,
  last_event_ts?: string,
  num_events?: number
}`
- EventRecord: one JSON line per event, example:
  `{
    "ts": 1730000000.123,
    "type": "step_end",
    "action": "files.read",
    "status": "ok",
    "elapsed_ms": 42
  }`

#### 3.2 Endpoints

- POST `/api/plan`
  - Body: PlanRequest
  - 200: PlanResponse

- POST `/api/validate`
  - Body: ValidateRequest (raw XML string)
  - 200: ValidateResponse

- POST `/api/run`
  - Body: RunRequest
  - Behavior:
    - Writes `xml` to `${artifacts_dir}/${run_id}/flow.xml` (for audit) and starts execution in a background thread.
    - Returns `run_id` immediately with `status: accepted`.

- GET `/api/runs`
  - Query: `limit`, `offset` (optional)
  - 200: `{ runs: RunSummary[], total: number }`

- GET `/api/runs/{run_id}`
  - 200: RunSummary (computed from events file)

- GET `/api/runs/{run_id}/events`
  - Streaming SSE (Content-Type: `text/event-stream`) of JSON event lines as they are appended to `events.jsonl`.
  - Query: `from_offset` or `tail` (optional) to support resuming streams.

- GET `/api/runs/{run_id}/artifacts/{path}`
  - Serves files inside the run directory (e.g., `dry_run_plan.json`, `dry_run_summary.txt`, `flow.xml`).
  - Must enforce path traversal protection.

- POST `/api/runs/{run_id}/resume`
  - Body: `{ xml?: string }` (if XML omitted, reuse existing `flow.xml` in run dir)
  - Starts execution with same `run_id` so the engine can load `checkpoints.json`.
  - Returns: `{ run_id: string, status: 'accepted' }`

- OPTIONAL (Future): POST `/api/runs/{run_id}/cancel`
  - Cooperative cancellation by tracking running threads/futures and signaling the engine. Not supported by engine today; design placeholder only.

Error conventions:

- 400 for validation errors (malformed XML, unsupported action params), 403 for sandbox violations, 404 when run not found, 409 for conflicting run lifecycle operations, 500 otherwise.

Security:

- Default: unauthenticated in dev.
- Prod: Bearer token via `DOER_API_AUTH_TOKEN` or integrate with a reverse proxy (e.g., JWT via OIDC) for authn/authz.
- Enforce `DOER_ALLOWED_DIRS` allowlist at server start; per-request overrides should be rejected in prod mode unless explicitly allowed.

---

### 4) Backend Implementation Plan

Proposed new server module layout (no engine changes):

```
doer/api/
  __init__.py
  app.py                # create_app(), mounts routers, configures CORS and auth deps
  config.py             # Pydantic BaseSettings for env/config
  models.py             # Pydantic request/response models (PlanRequest, RunRequest, etc.)
  runs.py               # run orchestration (start, resume, list, summarize)
  sse.py                # tail events.jsonl as SSE generator
  routes/
    planning.py         # /api/plan
    validate.py         # /api/validate
    runs.py             # /api/runs*, /api/runs/{id}*
server/
  main.py               # FastAPI entrypoint (e.g., `uvicorn doer.server.main:app`)
```

Key details:

- `config.py` BaseSettings
  - `artifacts_dir: Path = .doer/runs`
  - `allowed_dirs: list[Path]` from `DOER_ALLOWED_DIRS`
  - default concurrency/retry/timeout from env
  - `api_auth_token: str | None`

- Run orchestration (`runs.py`)
  - `start_run(xml: str, cfg: Config, overrides: ...) -> run_id`
    - Create `RunContext` with chosen defaults and `artifacts_dir`.
    - If provided, set `context.run_id = run_id` (resume) else generate one.
    - Persist `flow.xml` into run dir.
    - Execute `parse_flow` → `validate_flow` (return 400 if issues).
    - Spawn background thread to call `execute_flow(flow, context)`.
    - Maintain an in-memory map `{run_id: Future}` for state and potential future cancellation.
  - `summarize_run(run_id)` reads `events.jsonl` and computes `status`, `started_at`, `ended_at`, `num_events`.
  - `list_runs()` enumerates subdirs of `artifacts_dir` and summarizes.

- SSE streaming (`sse.py`)
  - Implements a generator that tails `${artifacts_dir}/${run_id}/events.jsonl`, yielding `data: {json}\n\n` frames.
  - Supports `from_offset` (byte offset) or `tail=N` to start from last N events.
  - Terminates when `run_end` is observed; otherwise holds file open and polls for new writes (with backoff).

- Auth dependency
  - If `api_auth_token` is set, require `Authorization: Bearer <token>`; else no-op in dev.

- Reuse existing engine/planner
  - Planning: `plan_flow()` with env-driven OpenRouter config.
  - Validation: `parse_flow()` + `validate_flow()` with `strict_xsd` flag.
  - Execution: `execute_flow()` using `RunContext` with server-configured defaults.

---

### 5) Frontend UI Plan

Tech stack: React + Vite + TypeScript + modern UI kit (e.g., Ant Design or Tailwind + Headless UI). Consume the FastAPI endpoints directly.

App routes and features:

- **Dashboard**
  - List recent runs with status, duration, and model usage indicator (if any).
  - Start new run (paste XML or jump to Planner) and quick links to artifacts.

- **Planner**
  - Form to enter `task`, select `model`, `temperature`, `max_tokens`.
  - Code editor (Monaco) to show generated XML with syntax highlighting.
  - Buttons: Validate, Save, Run.

- **New Run**
  - Paste or upload XML; set dry-run, concurrency defaults, allowed dirs (dev only), byte quotas.
  - Submit to `/api/run` → redirect to Run Detail.

- **Run Detail**
  - Live event stream via SSE, with a virtualized log viewer.
  - Summary sidebar: status, start/end time, run variables snapshot (if exposed later), model usage blocks.
  - Artifacts tab: download `flow.xml`, `dry_run_plan.json`, `dry_run_summary.txt` if present.
  - Resume button (if checkpoints exist) to POST `/api/runs/{run_id}/resume`.

- **Settings** (dev only)
  - Surface `artifacts_dir`, `allowed_dirs`, default concurrency/retry/timeout; not for prod multi-tenant use.

Front-end architecture notes:

- Create a typed client for the API endpoints.
- Use `EventSource` for SSE; reconnect on transient errors; resume via last-seen line/offset.
- Store UI state in URL (query params) for shareable views.
- Basic theming and responsive layout.

---

### 6) API and UI Contract Examples

Example: Plan a flow

```http
POST /api/plan
Content-Type: application/json

{
  "task": "Summarize all markdown files under docs/ into one file",
  "model": "openai/gpt-5-mini",
  "attempts": 2,
  "temperature": 0.1,
  "max_tokens": 1200,
  "name": "markdown_summary"
}
```

```json
{
  "xml": "<flow version=\"1.0\" name=\"markdown_summary\">..."
}
```

Example: Start a run

```http
POST /api/run
Content-Type: application/json

{
  "xml": "<flow version=\"1.0\" name=\"...\">...</flow>",
  "dry_run": true,
  "max_concurrency": 8,
  "default_retry": 1,
  "default_timeout_ms": 60000
}
```

```json
{ "run_id": "1f6f5e7c-0b47-4cf7-9c5c-2d4ad8c2b1a3", "status": "accepted" }
```

Example: Stream events (SSE)

```http
GET /api/runs/1f6f5e7c-0b47-4cf7-9c5c-2d4ad8c2b1a3/events
Accept: text/event-stream
```

Frames (server → client):

```
event: message
data: {"ts": 1730000000.1, "type": "run_start", "run_id": "...", "name": "..."}

event: message
data: {"ts": 1730000000.3, "type": "step_start", "action": "files.glob", "attempt": 1}

event: message
data: {"ts": 1730000000.8, "type": "step_end", "action": "files.glob", "status": "ok", "elapsed_ms": 480}

event: message
data: {"ts": 1730000012.2, "type": "run_end", "status": "ok"}
```

---

### 7) Non-Functional Considerations

- **Performance**: The engine already supports bounded parallelism; the API should avoid over-subscribing CPU by limiting concurrent runs (thread pool size) and trusting per-run step concurrency.
- **Reliability**: Use atomic writes for `flow.xml` and artifacts; return early after accepting runs; guard against malformed XML.
- **Security**: Enforce `allowed_dirs`. Never echo secrets in logs or events. Validate query/file paths and sanitize artifact retrieval.
- **Observability**: Log API access; optionally expose `/healthz` and `/metrics` (Prometheus) separately.
- **Portability**: Avoid heavyweight deps; stick to `fastapi`, `uvicorn`, and `sse-starlette` (optional) if needed.

---

### 8) Deliverables and Directory Changes

New files and updates (proposal):

- `doer/api/app.py` (FastAPI app factory, CORS, routers, auth dependency)
- `doer/api/config.py` (BaseSettings and runtime config)
- `doer/api/models.py` (Pydantic request/response models)
- `doer/api/runs.py` (run orchestration helpers)
- `doer/api/sse.py` (SSE tail implementation)
- `doer/api/routes/planning.py`, `validate.py`, `runs.py` (routers)
- `doer/server/main.py` (ASGI entrypoint)
- `pyproject.toml` additions: `fastapi`, `uvicorn[standard]`, optional `sse-starlette`

Frontend (proposal, separate folder/repo or within `ui/`):

- `ui/` with Vite React TS app and API client
  - `src/pages/Dashboard.tsx`, `Planner.tsx`, `NewRun.tsx`, `RunDetail.tsx`, `Settings.tsx`
  - `src/components/LogStream.tsx`, `CodeEditor.tsx`, `RunSummaryCard.tsx`
  - `src/api/client.ts` (axios or fetch wrappers)

---

### 9) Implementation Checklist

Backend (FastAPI):

- [ ] Create `config.py` with BaseSettings mapping environment variables.
- [ ] Implement `app.py` with CORS, auth dependency, and router inclusion.
- [ ] Define models in `models.py` for Plan/Validate/Run requests and responses.
- [ ] Implement planning route calling `plan_flow` and returning XML.
- [ ] Implement validation route using `parse_flow` and `validate_flow`.
- [ ] Implement run creation: persist `flow.xml`, prepare `RunContext`, start background thread calling `execute_flow`.
- [ ] Implement summarize and list operations over `artifacts_dir`.
- [ ] Implement SSE stream that tails `events.jsonl`.
- [ ] Implement resume endpoint using existing `run_id` and optional new XML.
- [ ] Add `/healthz` and optional `/metrics`.
- [ ] Add simple bearer auth (optional) using `DOER_API_AUTH_TOKEN`.

Frontend (React):

- [ ] Scaffold Vite React TS app with routing and basic layout.
- [ ] Implement Dashboard (list runs via `/api/runs`).
- [ ] Implement Planner (calls `/api/plan`, shows XML editor; validate and run).
- [ ] Implement New Run page (POST `/api/run`).
- [ ] Implement Run Detail with SSE log streaming and artifacts listing.
- [ ] Implement Settings (dev-only reflection of server config).

Testing:

- [ ] Add FastAPI tests via `TestClient` for all endpoints and error cases.
- [ ] Add SSE integration test that appends to a temp `events.jsonl` and verifies client receives frames.
- [ ] Add E2E smoke: plan → validate → run (dry-run) → stream events → summarize.

---

### 10) Risks and Mitigations

- **Cancellation**: Engine lacks cancellation; future work to add cooperative cancellation in `executor` and expose `/cancel`.
- **Multi-tenant security**: Current sandboxing is path-based; a multi-tenant deployment may need container isolation or per-tenant sandboxes.
- **Run data growth**: Implement retention policies (e.g., delete runs older than N days) as a maintenance task.
- **Streaming reliability**: SSE over long-lived connections needs heartbeat and reconnection logic; include `:keepalive` comments or periodic pings.

---

### 11) Example Server Skeleton (Illustrative Only)

```python
# doer/api/app.py
from fastapi import FastAPI
from .config import get_settings
from .routes import planning, validate, runs

def create_app() -> FastAPI:
    app = FastAPI(title="Doer API")
    settings = get_settings()
    app.include_router(planning.router, prefix="/api")
    app.include_router(validate.router, prefix="/api")
    app.include_router(runs.router, prefix="/api")
    return app
```

```python
# doer/server/main.py
from doer.api.app import create_app

app = create_app()
```

Run locally:

```bash
uvicorn doer.server.main:app --reload
```

---

### 12) Timeline (Indicative)

- Day 1–2: Backend scaffolding, config, plan/validate endpoints.
- Day 3–4: Run orchestration, SSE streaming, list/summarize runs.
- Day 5: Resume support, artifact download, auth.
- Day 6–7: Frontend scaffolding and core pages (Dashboard, Run Detail, Planner).
- Day 8: Tests (API + SSE), polish, docs.

---

This plan keeps the engine and planner untouched, adds a thin HTTP layer for orchestration and observability, and ships a lightweight but effective UI for everyday use.


