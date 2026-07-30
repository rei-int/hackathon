# hackathon

## Cursor Cloud specific instructions

### Repository state

This repository is currently a **starter/scaffold** with no application code yet. It contains:

- `research_agent.textproto` — a protobuf text-format config describing a `research-agent` (an agentic loop with a prompt, tool declarations, and `max_iterations`). There is **no `.proto` schema** committed for it, so it cannot be schema-validated yet.
- `.gitignore` — ignores `.venv/`, signaling this is intended to be a **Python** project.

There is currently no dependency manifest (`requirements.txt`, `pyproject.toml`), no build system, no tests, and no runnable application. Lint/test/build commands do not exist yet.

### Environment

- The startup update script creates a Python 3.12 virtualenv at `.venv/`. Activate with `source .venv/bin/activate` (or call `.venv/bin/python`).
- The system package `python3.12-venv` is required for `python3 -m venv` to work and is provided by the environment snapshot (not the update script).
- When dependencies are added later, put them in `requirements.txt` (the update script will `pip install -r requirements.txt` into `.venv/` automatically) or `pyproject.toml`.
