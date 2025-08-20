# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Doer is an LLM-orchestrated task automation system using XML-defined flows. A planner (LLM via OpenRouter) outputs validated XML plans, and the engine executes them locally with strict safety guards, observability, and deterministic semantics.

## Key Commands

### Testing
```bash
# Run all tests
python -m unittest -q

# Run a specific test file
python -m unittest tests.test_executor_files -q

# Run tests in discovery mode (from project root)
python -m unittest discover -t . -q
```

### Linting and Formatting
```bash
# Format code with Black (140 char line length)
black doer/ tests/

# Run Ruff linter with autofix
ruff check --fix doer/ tests/

# Check formatting without changes
black --check doer/ tests/
```

### Running and Validating Flows
```bash
# Validate a flow
python -m doer.cli validate <flow.xml> [--strict-xsd]

# Dry-run a flow (no side effects)
python -m doer.cli run <flow.xml> --dry-run

# Execute a flow
python -m doer.cli run <flow.xml>

# Plan a flow from task description (requires OPENROUTER_API_KEY)
python -m doer.cli plan "Your task description" --model anthropic/claude-3.5-sonnet:beta --out planned.xml

# View run events
python -m doer.cli events --artifacts-dir .doer/runs
```

## Architecture

### Core Components

1. **Engine** (`doer/engine/`)
   - `parser.py`: Parses DoerFlow XML into internal representation
   - `validator.py`: Structural validation + optional XSD validation
   - `executor.py`: Executes flows with control flow (sequence, parallel, foreach, if, switch)
   - `context.py`: RunContext manages variables, scoping, sandboxing, and quotas
   - `interpolate.py`: Variable interpolation (`${var}` syntax)
   - `logger.py`: Event logging to JSONL

2. **Planner** (`doer/planner/`)
   - `plan.py`: Main planner that generates XML flows from task descriptions
   - `openrouter_client.py`: OpenRouter API integration
   - `prompt.py`: System prompts and instructions for the planner

3. **Actions** (`doer/actions/`)
   - `filesystem.py`: File operations (glob, read, write, copy, move, delete, mkdir)
   - `text.py`: Text manipulation (split)
   - `chunk.py`: File chunking with overlap support
   - `llm.py`: LLM generation via OpenRouter
   - `todo.py`: Local JSON-based todo list management
   - `specs.py`: Action specifications provided to the planner

4. **CLI** (`doer/cli.py`)
   - Entry point for all commands: validate, run, plan, events
   - Config loading from doer.yaml/yml/json
   - Environment variable management

### DoerFlow XML Schema

Located at `doer/engine/xml_schema/doerflow-v1.xsd`. Key elements:
- `<flow>`: Root element with variables and steps
- `<step>`: Individual action with retry/timeout/error policies
- Control flow: `<sequence>`, `<parallel>`, `<foreach>`, `<if>`, `<switch>`
- Variable assignment: `<assign var="name" from="result.field"/>`
- Error handling: `on_error` attribute (fail/continue/skip) and `capture_error_to`

### Execution Model

1. **Variable Scoping**: Global variables at flow level, block-scoped within control structures
2. **Sandboxing**: Path operations restricted to `DOER_ALLOWED_DIRS` (defaults to cwd)
3. **Quotas**: Per-run byte limits for reads/writes (`DOER_MAX_BYTES_READ/WRITE`)
4. **Concurrency**: Configurable max concurrency for parallel/foreach blocks
5. **Checkpointing**: Resume support via `checkpoints.json` in run directory
6. **Dry-run**: Validates and simulates execution without side effects

## Environment Variables

Key environment variables (can be set in `.env` file):
- `OPENROUTER_API_KEY`: Required for LLM operations
- `OPENROUTER_REFERER`: Attribution URL for OpenRouter
- `OPENROUTER_TITLE`: App name for OpenRouter
- `DOER_ALLOWED_DIRS`: Comma-separated allowed directories for file operations
- `DOER_MAX_CONCURRENCY`: Default max concurrency for parallel operations
- `DOER_DEFAULT_RETRY`: Default retry count for steps
- `DOER_DEFAULT_TIMEOUT_MS`: Default timeout in milliseconds
- `DOER_MAX_BYTES_READ`: Per-run read quota in bytes
- `DOER_MAX_BYTES_WRITE`: Per-run write quota in bytes

## Development Conventions

- **Line Length**: 140 characters (configured in Black, Ruff, Flake8)
- **Python Version**: 3.11+ required
- **Testing**: All new features should include tests
- **Imports**: Use `from __future__ import annotations` for forward references
- **Error Handling**: Actions should raise clear exceptions with context
- **Logging**: Use structured event logging via RunContext

## Testing Strategy

- Unit tests for individual components (parser, validator, interpolation)
- Integration tests for complete flows
- Golden tests for planner output validation
- Test files in `tests/` with `test_*.py` naming convention
- Golden XML files in `tests/goldens/`