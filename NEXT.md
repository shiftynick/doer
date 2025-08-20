# TODO NEXT WHEN RETURNING

- I added real test to the input.txt test, but the llm summarize example outputs an empty summary.txt
- need to start really testing the planner
- build an api/ui for the planner/runner

# OTHER FROM OLD PROGRESS TRACKER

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
