## Doer: LLM‑Orchestrated Task Automation via XML‑Defined Flows (PRD)

### Summary
Doer is a Python system where a master LLM plans structured process flows in XML and an engine executes them. The LLM does not call tools directly; instead it outputs a validated XML flow (DoerFlow v1) composed of well‑defined actions (file I/O, batch processing, to‑do management, LLM transforms, etc.). All LLM calls route through OpenRouter.

---

### Goals
- Provide a deterministic, auditable automation framework where the LLM’s responsibility is planning only, not execution.
- Define a compact XML schema (DoerFlow v1) for plans that supports sequencing, branching, loops, parallelism, variable scoping, timeouts, and retries.
- Offer an extensible action catalog with strict input/output schemas (JSON Schema) and safe side‑effects (filesystem sandbox, quotas).
- Integrate OpenRouter for LLM generation with robust validation and auto‑repair of planner output.
- Ship a CLI and optional API server for planning, validating, dry‑running, and executing flows.

### Non‑Goals (v1)
- Arbitrary network access or web automation.
- Distributed execution across machines.
- UI beyond minimal CLI (optional simple HTTP UI can follow).

---

### Personas
- Power user / developer: writes prompts, runs flows locally, extends actions.
- Data/ops engineer: batch processes files, enforces policies, needs audit logs.
- Team lead: wants reproducible, reviewable plans versus opaque agent runs.

### Primary Use Cases
- Summarize/transform large sets of local files (e.g., all markdowns → summaries).
- Refactor/rename files in controlled batches with review.
- Manage local to‑do lists for project chores (create/list/update/complete items).
- Create structured datasets by chunking and LLM‑labeling text at scale.

---

### Functional Requirements
1) Planning
- The master planner (LLM via OpenRouter) returns only DoerFlow XML.
- The planner receives: task brief, action catalog manifest, schema summary, and examples.
- Plans must validate against DoerFlow XSD; invalid plans are auto‑repaired by re‑prompting with validator errors.

2) Execution
- Flow execution parses XML → compiles to a DAG → executes steps with variables and scoping.
- Control flow: sequence, parallel (bounded), foreach, if, switch.
- Each step supports retry, timeout, and on_error policies (continue|skip|fail).
- Outputs assign to variables; no implicit side‑effects besides action semantics.

3) Actions
- Actions are pluggable Python modules with JSON Schema input/output.
- v1 catalog: files.glob, files.read, files.write, files.copy, files.move, files.delete, files.mkdir, text.split, loop.chunk_files, llm.generate, todo.create_list, todo.add_item, todo.update_item, todo.complete_item, todo.delete_item, todo.list_items.

4) Validation & Safety
- XSD validation + custom rules (path allowlist, quotas, forbidden constructs).
- Dry‑run shows resolved plan and effects without side‑effects.
- Checkpointing: record step outputs; enable resume.

5) Observability
- Structured logs per run/step (start/end, duration, retries, redacted params, summarized outputs).
- Artifacts: captured XML, resolved plan JSON, outputs, errors.

6) Interfaces
- CLI: plan, validate, dry‑run, run, events.
- Optional HTTP API (FastAPI): submit task, get plan, execute plan, stream events.

---

### Non‑Functional Requirements
- Security: filesystem sandbox (allowlist), size/CPU/memory/time quotas, secret hygiene.
- Reliability: idempotent writes (temp + atomic move), retries with jitter, exponential backoff.
- Performance: bounded parallelism; large file streaming; chunked processing.
- Portability: Python 3.11+; minimal deps; works offline except for LLM calls.
- Testability: unit, integration, golden XML plans; deterministic dry‑runs. Current suite: 22 tests (1 skipped when `xmlschema` unavailable).

---

### High‑Level Architecture

- Master Planner (LLM via OpenRouter)
  - Inputs: task brief, action catalog manifest, XML schema summary, examples.
  - Output: DoerFlow XML (validated).

- Flow Executor
  - XML parser/validator (XSD + custom checks).
  - Planner output → internal DAG → execution engine.
  - Variable store and scoping; interpolation (e.g., ${var.path}).
  - Error handling: retry, timeout, on_error.
  - Checkpointing and resume.

- Action Catalog
  - Registry exposes actions (name, description, input/output schema).
  - Each action implements `execute(params, context) -> result`.
  - Side‑effects confined to declared semantics; safety checks applied.

- State & Storage
  - Run metadata, logs, and artifacts saved under a run directory.
  - Optional persistence for to‑do lists (local JSON by default).

- Observability
  - Structured logs; optional event stream (CLI TUI / HTTP SSE).

- Interfaces
  - CLI for plan/validate/run/events; optional FastAPI service.
  - `doer run --max-concurrency` sets a default cap (overridable per-block); can also read `DOER_MAX_CONCURRENCY`.

---

### OpenRouter Integration (Authoritative Details)

- Base URL: `https://openrouter.ai/api/v1`
- Chat Completions endpoint: `POST /chat/completions`
- Authentication: `Authorization: Bearer ${OPENROUTER_API_KEY}`
- Recommended headers:
  - `HTTP-Referer: https://your.app.domain` (full URL for attribution)
  - `X-Title: Doer` (app name)
- Models: `GET /models` to enumerate models/features; model name is required in requests.
- Streaming: optional; planner defaults to non‑streamed responses for validation stability.
- Backoff: implement retries on 429/5xx with jitter; respect rate‑limit headers when provided.

Python example (httpx):

```python
import os, httpx

headers = {
    "Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}",
    "Content-Type": "application/json",
    "HTTP-Referer": "https://your.app.domain",
    "X-Title": "Doer",
}

payload = {
    "model": "anthropic/claude-3.5-sonnet:beta",
    "messages": [
        {"role": "system", "content": "You output valid DoerFlow XML only."},
        {"role": "user", "content": "Task: Summarize all .md files in /docs."}
    ]
}

with httpx.Client(timeout=90) as client:
    r = client.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=payload)
    r.raise_for_status()
    xml = r.json()["choices"][0]["message"]["content"]
```

Python example (OpenAI client pointed at OpenRouter):

```python
import os
from openai import OpenAI

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.environ["OPENROUTER_API_KEY"],
)

resp = client.chat.completions.create(
    model="openai/gpt-4o-mini",
    messages=[
        {"role": "system", "content": "You output valid DoerFlow XML only."},
        {"role": "user", "content": "Task: Create a todo list with 3 items."}
    ],
)
xml = resp.choices[0].message.content
```

Notes:
- Enforce plain text responses for planner; if a model offers structured JSON output, do not rely on it for XML generation—use strict XSD validation instead.
- Log token usage and model name per call.

---

### DoerFlow v1 (XML) — Design & Semantics

Principles
- Human‑reviewable, compact, and deterministic.
- Explicit variable assignment; no hidden state.
- Control flow primitives only (sequence/parallel/foreach/if/switch).
- Step‑level policies: retry, timeout_ms, on_error, capture_error_to (errors can be captured to a variable when continuing/skipping).

Root structure
```
<flow version="1.0" name="...">
  <meta>...</meta>
  <inputs>...</inputs>
  <variables>...</variables>
  <steps> ... control flow and steps ... </steps>
  <outputs>...</outputs>
</flow>
```

Common child elements
- `<step id name>`
  - `<action>`: action name, e.g., `files.read`.
  - `<params>`: action parameters; arbitrary nested elements that map to dict.
  - `<assign var from>`: map action output fields to variables (e.g., `from="result.text"`).
  - Attributes: `retry`, `timeout_ms`, `on_error`.
- `<sequence>`: ordered children.
- `<parallel max_concurrency?>`: children execute concurrently.
- `<foreach items as mode? max_concurrency?>`: iterates items into loop var.
- `<if test>`: boolean expression; `<then>` and optional `<else>`.
- `<switch expr>`: multiple `<case value>` and optional `<default>`.

Variable interpolation
- Syntax: `${var}` or `${obj.field}` (JSONPath‑like dotted fields).
- Scope: global at `<flow>`; block‑scoped within `sequence/foreach/if`.

Example: summarize `.md` files into `.summary.md`

```xml
<flow version="1.0" name="md_summarizer">
  <variables>
    <var name="root" type="path" value="/workspace/docs"/>
    <var name="model" type="string" value="anthropic/claude-3.5-sonnet:beta"/>
  </variables>
  <steps>
    <step id="glob" name="find_markdown">
      <action>files.glob</action>
      <params>
        <dir>${root}</dir>
        <include>**/*.md</include>
        <exclude>**/*.summary.md</exclude>
      </params>
      <assign var="md_files" from="result.paths"/>
    </step>

    <foreach id="iter" name="summarize_each" items="${md_files}" as="file_path">
      <sequence>
        <step id="read" name="read_file">
          <action>files.read</action>
          <params><path>${file_path}</path></params>
          <assign var="content" from="result.text"/>
        </step>

        <step id="summ" name="summarize">
          <action>llm.generate</action>
          <params>
            <model>${model}</model>
            <system>You are a helpful assistant. Summarize the content.</system>
            <prompt>${content}</prompt>
            <max_tokens>600</max_tokens>
          </params>
          <assign var="summary" from="result.text"/>
        </step>

        <step id="write" name="write_summary">
          <action>files.write</action>
          <params>
            <path>${file_path}.summary.md</path>
            <text>${summary}</text>
            <create_parents>true</create_parents>
          </params>
        </step>
      </sequence>
    </foreach>
  </steps>
 </flow>
```

---

### DoerFlow v1 — XSD (excerpt)

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema" elementFormDefault="qualified">
  <xs:element name="flow">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="meta" minOccurs="0"/>
        <xs:element name="inputs" minOccurs="0"/>
        <xs:element name="variables" minOccurs="0"/>
        <xs:element name="steps" minOccurs="1"/>
        <xs:element name="outputs" minOccurs="0"/>
      </xs:sequence>
      <xs:attribute name="version" type="xs:string" use="required"/>
      <xs:attribute name="name" type="xs:string" use="required"/>
    </xs:complexType>
  </xs:element>

  <xs:element name="steps">
    <xs:complexType>
      <xs:sequence maxOccurs="unbounded">
        <xs:choice>
          <xs:element ref="step"/>
          <xs:element ref="sequence"/>
          <xs:element ref="parallel"/>
          <xs:element ref="if"/>
          <xs:element ref="foreach"/>
          <xs:element ref="switch"/>
        </xs:choice>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="step">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="action" type="xs:string"/>
        <xs:element name="params" minOccurs="0"/>
        <xs:element name="assign" minOccurs="0" maxOccurs="unbounded"/>
      </xs:sequence>
      <xs:attribute name="id" type="xs:ID" use="required"/>
      <xs:attribute name="name" type="xs:string" use="required"/>
      <xs:attribute name="retry" type="xs:nonNegativeInteger" use="optional"/>
      <xs:attribute name="timeout_ms" type="xs:nonNegativeInteger" use="optional"/>
      <xs:attribute name="on_error" type="xs:string" use="optional"/>
    </xs:complexType>
  </xs:element>
  <!-- sequence/parallel/if/foreach/switch element definitions follow similarly in code -->
</xs:schema>
```

Full XSD will be implemented in code and shipped under `engine/xml_schema/doerflow-v1.xsd`.

---

### Action Catalog (v1)

Common conventions
- Inputs/outputs documented as JSON Schema. Engine validates inputs before execution.
- `result` is the top‑level output object; `<assign from="result.field">` binds subfields to variables.
- Side‑effects are explicit; destructive actions require `confirm_overwrite=true` or similar.

Files
- `files.glob(dir, include, exclude?) -> { paths: [string] }`
- `files.read(path, encoding?="utf-8", max_bytes?) -> { text: string, bytes?: string }`
- `files.write(path, text?|bytes?, mode?="overwrite", create_parents?=true) -> { written_bytes: int }`
- `files.copy(src, dst, overwrite?=false) -> { ok: bool }`
- `files.move(src, dst, overwrite?=false) -> { ok: bool }`
- `files.delete(path) -> { ok: bool }`
- `files.mkdir(path, parents?=true, exist_ok?=true) -> { ok: bool }`

Text & Looping
- `text.split(text, by, max_chunks?) -> { chunks: [string] }`
- `loop.chunk_files(paths, chunk_size, overlap?) -> { chunks: [{ path, index, text }] }`

LLM
- `llm.generate(model, system?, prompt, temperature?=0.2, max_tokens?=800) -> { text: string, usage?: object }`

Todo (local JSON store)
- `todo.create_list(name) -> { list_id: string }`
- `todo.add_item(list_id, title, notes?, priority?) -> { item_id: string }`
- `todo.update_item(list_id, item_id, title?, notes?, priority?, completed?) -> { ok: bool }`
- `todo.complete_item(list_id, item_id) -> { ok: bool }`
- `todo.delete_item(list_id, item_id) -> { ok: bool }`
- `todo.list_items(list_id) -> { items: [ { item_id, title, notes?, priority?, completed } ] }`

---

### Execution Semantics

Variables & Scoping
- `<variables>` define global defaults; blocks introduce nested scopes.
- Interpolation resolves before action execution; undefined references are validation errors unless `allow_undefined` explicitly set in step.

Control Flow
- `sequence`: ordered execution.
- `parallel`: children run concurrently with `max_concurrency` cap.
- `foreach`: supports `mode="serial|parallel"` and `max_concurrency`.
- `if`: boolean expression language with safe operators on variables only.
- `switch`: literal match on `expr` against case values.

Errors & Policies
- Step attributes: `retry` (default from config), `timeout_ms`, `on_error`.
- `on_error=continue` records error into `capture_error_to` if provided.
- Retries use exponential backoff with jitter; per‑action can override.

Checkpointing & Resume
- Engine records successful step outputs; on resume, skips completed steps unless `force`.
- File writes use temp path + atomic move to ensure idempotence.

Dry‑Run
- Validates XML/XSD and custom rules; resolves globs; prints proposed writes and counts; never mutates FS nor calls LLM.
- When `--artifacts-dir` is set, saves a `dry_run_plan.json` alongside `events.jsonl` for audit.

Sandboxing & Quotas
- Path allowlist (env/config). Deny parent traversals; enforce `max_bytes_read`/`max_bytes_write` per step and per run (configurable via env/config).

---

### Configuration

Environment variables
- `OPENROUTER_API_KEY` (required)
- `DOER_ALLOWED_DIRS` (comma‑separated path allowlist)

App config (YAML)
```yaml
model: anthropic/claude-3.5-sonnet:beta
planner:
  system_preamble: "You output valid DoerFlow XML only."
  max_repair_attempts: 2
engine:
  max_concurrency: 4
  default_retry: 2
  default_timeout_ms: 60000
sandbox:
  allowed_dirs:
    - /Users/shifty/Code
  max_bytes_read: 10485760
  max_bytes_write: 10485760
logging:
  level: info
```

---

### Observability
- JSON logs with run_id, step_id, timestamps, durations, retries, status.
- Event stream (optional) for live UI; store run artifacts under `.doer/runs/<run_id>/`.
 - Dry-run artifacts include a concise summary file with estimated token usage and rough cost per run.

---

### Testing & QA
- Unit tests: parser, validator, variable interpolation, action validation.
- Integration tests: end‑to‑end flows (file summaries, todo scenarios).
- Golden tests: planner prompts → stable XML flows validated against XSD.
- Fault injection: timeouts, 429s from OpenRouter, filesystem errors.

---

### Delivery Plan & Acceptance Criteria

Phase 0 — Foundations (Week 1)
- Implement `DoerFlow v1` XSD and validator; engine skeleton (parse, sequence).
- Actions: files.read, files.write, files.glob.
- CLI: `doer validate <flow.xml>`, `doer run <flow.xml>`.
Acceptance:
- Valid flow executes sequence; invalid flow yields actionable errors.

Phase 1 — Control Flow & Robustness (Week 1–1.5)
- Add foreach, if, parallel; retries, timeouts; structured logging; sandbox allowlist.
Acceptance:
- Batch file processing flow runs successfully; dry‑run enumerates effects.

Phase 2 — LLM Integration (Week 1)
- OpenRouter client; `llm.generate` action; rate‑limit handling; usage logging.
Acceptance:
- Markdown summarizer flow completes with real LLM; token usage recorded.

Phase 3 — Planner (Week 1–1.5)
- Prompt templates; XML‑only outputs; auto‑repair on invalid XML.
Acceptance:
- Given a new task brief, planner emits a valid flow that passes XSD and executes.

Phase 4 — Todo & Polish (Week 1)
- todo.* actions (local JSON); resume support; examples; docs.
Acceptance:
- End‑to‑end demo for todo list creation and updates via planned XML.

---

### Risks & Mitigations
- Hallucinated or non‑compliant XML → strict XSD + validator feedback loop + schema‑focused models.
- Large files and memory pressure → stream reads, chunking actions, bytes quotas.
- Rate limits/timeouts → exponential backoff, concurrency caps, circuit‑breaker.
- Unsafe filesystem mutations → allowlists, explicit overwrite flags, dry‑run defaults.

---

### Open Questions
- Should we support JSONPath expressions beyond dotted fields? (complex queries vs simplicity)
- Need optional remote stores for artifacts (S3, etc.)?
- Add network actions with domain allowlists in v2?

---

### Glossary
- DoerFlow: The XML schema describing executable plans.
- Planner: The LLM that emits DoerFlow XML using OpenRouter.
- Action: A typed, sandboxed operation executed by the engine.
- Engine: Parser, validator, and runtime that executes DoerFlow.

---

### Appendix A — Planner Prompt (template, excerpt)

System
```
You are the Doer planner. Output ONLY valid DoerFlow v1 XML.
Use only the provided actions. Respect the XSD. No explanations.
```

User (example)
```
Task: Summarize all .md files under /workspace/docs into .summary.md files next to them.
Constraints: Use model anthropic/claude-3.5-sonnet:beta. Exclude *.summary.md.
```

---

### Appendix B — Example Flow (todo list)

```xml
<flow version="1.0" name="todo_inbox_triage">
  <variables><var name="list_name" type="string" value="Inbox"/></variables>
  <steps>
    <step id="new" name="create_list">
      <action>todo.create_list</action>
      <params><name>${list_name}</name></params>
      <assign var="list_id" from="result.list_id"/>
    </step>
    <foreach id="seed" name="seed_items" items='["Read backlog","Refactor utils","Write tests"]' as="title">
      <step id="add" name="add_item">
        <action>todo.add_item</action>
        <params><list_id>${list_id}</list_id><title>${title}</title></params>
      </step>
    </foreach>
  </steps>
 </flow>
```


