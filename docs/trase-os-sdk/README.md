# Trase OS SDK

Build agents, custom tools, and workflows against the Trase platform from your laptop.

## Documentation

- **Docs site:** https://trasesystems.github.io/trase-os-sdk/ (versioned by release tag: `/latest/`, `/vX.Y.Z/`)
- **Local preview:** `docs/` — `./scripts/serve_docs.sh`
- **Contributing (internal):** `CONTRIBUTING.md`

```bash
pip install -r requirements-docs.txt
./scripts/serve_docs.sh
```

## Installation

**Prerequisites:** Python 3.13+, and a github account with access to this repo. The commands below use SSH; if you don't have a GitHub SSH key set up, see [No SSH key? Install over HTTPS](#no-ssh-key-install-over-https) below.

> ⚠️ Do not install this from inside the Trase monorepo. The SDK is consumed as a standalone package; the monorepo's automatically always has the latest version of the SDK.

### (Optional) Create a venv to install into

```bash
python3.13 -m venv <path_to_venv>
source <path_to_venv>/bin/activate
```

### Pin to a stable tag (recommended)

```bash
pip install --upgrade "git+ssh://git@github.com/TraseSystems/trase-os-sdk.git@v0.1.0#subdirectory=python"
```

### Or track latest change on main

```bash
pip install -v "git+ssh://git@github.com/TraseSystems/trase-os-sdk.git@main#subdirectory=python"

# Later, refresh to the latest commit on main:
pip install --upgrade --force-reinstall \
    "git+ssh://git@github.com/TraseSystems/trase-os-sdk.git@main#subdirectory=python"
```

### Or install from a monorepo branch to test SDK changes from a branch

```bash
pip install --upgrade --force-reinstall \
    "git+ssh://git@github.com/TraseSystems/trase-monorepo.git@<branch>#subdirectory=trase-os-sdk/python"
```

### No SSH key? Install over HTTPS

If the SSH commands above fail with `Host key verification failed` (or `Permission denied (publickey)`), you don't have a GitHub SSH key configured. Swap the `git+ssh://git@github.com/` prefix for `git+https://github.com/` and authenticate over HTTPS instead. For example, the stable-tag install becomes:

```bash
pip install --upgrade "git+https://github.com/TraseSystems/trase-os-sdk.git@v0.1.0#subdirectory=python"
```

Because the repo is private, HTTPS still needs credentials. Either authenticate the Git credential helper once with the GitHub CLI:

```bash
gh auth login          # choose "HTTPS" when prompted
gh auth setup-git      # store the credentials for git to use
```

or embed a personal access token (with `repo` scope) directly in the URL:

```bash
pip install --upgrade "git+https://<TOKEN>@github.com/TraseSystems/trase-os-sdk.git@v0.1.0#subdirectory=python"
```

The same `git+ssh://git@github.com/` → `git+https://github.com/` substitution works for every install command in this section (main, monorepo branch, etc.).

## Quickstart

### 0. Authenticate

Before any of the lifecycle commands will work, log in. If you don't have an account, contact someone at Trase.

```bash
trase-os-sdk login
```

This opens your browser to the workflow studio and persists a refresh token under `~/.local/state/trase-os-sdk/auth.json` (mode `0600`).

You normally only need to do this once. Logging in stores a long-lived credential, and the SDK refreshes short-lived access tokens from it automatically, so routine use doesn't require logging in again. If a command returns a `NotAuthenticated` error (for example, because the credential was revoked), re-run `trase-os-sdk login`.

#### Headless / non-interactive use (containers, cron, CI)

`auth.json` is a portable credential, so an environment with no browser can reuse a login performed elsewhere:

1. On a machine with a browser, run `trase-os-sdk login` once.
2. Set `access_token` to `""` and `access_token_expires_at` to `0` (set them, don't delete the fields). The SDK then refreshes from the offline token (the `refresh_token` field) on first use, so what you inject is effectively just the offline token plus the issuer and client id.
3. Copy the resulting `~/.local/state/trase-os-sdk/auth.json` into the headless environment. Either place it at the same path, or set `XDG_STATE_HOME` so the file resolves to `$XDG_STATE_HOME/trase-os-sdk/auth.json`.
4. In the headless environment, run the SDK normally, without calling `trase-os-sdk login`. It reads the credential and refreshes access tokens on its own, with no browser and no further logins.

Treat `auth.json` as a secret: it is a live credential that acts as you. Keep it `0600`, inject it through your platform's secret mechanism rather than baking it into an image, and never commit it.

Rotate before the credential expires. The injected credential is valid for up to 60 days from the login that created it, and refreshing access tokens does not extend that window. Once it lapses, the SDK can no longer refresh and commands will fail with `NotAuthenticated`. To keep an app running with no gap, re-run `trase-os-sdk login` on a browser machine and re-inject the new `auth.json` before the 60 days are up.

If you believe your `auth.json` may have been exposed or leaked, report it to someone at Trase right away so all your offline sessions can be revoked, then run `trase-os-sdk login` to get a fresh credential.

The lifecycle below is **create → run → (update → run)\* → delete**. Each step is a separate subcommand so you can wire them into scripts, CI, and any other automation without owning the publish state-machine yourself.

### 1. Create an agent

A workflow is one or more steps; the simplest is a single step that's an agent with some tools. You can author it three ways — all three end with a registered + published definition and print its `definitionId`.

#### A. Inline from stdin (heredoc)

The most paste-friendly path — copy a `.textproto` straight out of an editor:

```bash
trase-os-sdk create-workflow - <<'EOF'
name: "research-agent"
step: {
  id: "researcher"
  agent: {
    prompt: "You are a thorough research assistant. Research the provided question using Wikipedia and academic sources. Gather facts, context, and relevant scholarly perspectives. Write a comprehensive summary (4-6 sentences) covering what you found, then call final_answer."
    tool: { tool_name: "wikipedia_page_title_search" }
    tool: { tool_name: "wikipedia_page_content" }
    tool: { tool_name: "academic_metadata" }
    tool: {
      tool_name: "final_answer"
      description: "Call with a comprehensive 4-6 sentence research summary covering facts and scholarly context."
      exit_loop: true
    }
    max_iterations: 12
  }
}
EOF
```

#### B. From a text file

Save the same textproto to `research-agent.textproto` and pass the path:

```bash
trase-os-sdk create-workflow research-agent.textproto
```

#### C. From a Python builder module

For parameterized or programmatically-constructed workflows, write a `.py` module that exposes a top-level `workflow = Workflow(...)`:

```python
# research_agent.py
from trase_os_sdk.proto.workflow_pb2 import AgentStep, AgentTool, Step, Workflow

workflow = Workflow(
    name="research-agent",
    step=[
        Step(
            id="researcher",
            agent=AgentStep(
                prompt="You are a thorough research assistant. ...",
                tool=[
                    AgentTool(tool_name="wikipedia_page_title_search"),
                    AgentTool(tool_name="wikipedia_page_content"),
                    AgentTool(tool_name="academic_metadata"),
                    AgentTool(
                        tool_name="final_answer",
                        description="Call with a comprehensive 4-6 sentence research summary.",
                        exit_loop=True,
                    ),
                ],
                max_iterations=12,
            ),
        ),
    ],
)
```

Then:

```bash
trase-os-sdk create-workflow research_agent.py
```

All three commands print:

```
Loaded workflow from - <sourceLabel>
Created workflow definition: <definitionId>
Studio: https://os.trase.ai/workflows/<definitionId>
<definitionId>
```

The last line is the bare `definitionId`, so you can capture it in a shell variable:

```bash
export id=<definitionId>
```

The `Studio:` URL is the same workflow rendered in the Workflow Studio UI in your browser — anything you can do here from the CLI (trigger runs, view results, edit the definition) you can also do in the UI, and changes made in either place show up in the other. Use whichever fits the moment: CLI for scripting and CI, UI for poking around interactively or showing a coworker.

#### Validate before you deploy

Check a textproto locally — no login, no network — before `create-workflow`:

```bash
trase-os-sdk validate research-agent.textproto
# or the same heredoc you would pipe to create-workflow:
trase-os-sdk validate - <<'EOF'
name: "research-agent"
...
EOF
```

With local tools, pass the same `--with-local-tools` flags as `create-workflow`; the validator patches routing and checks `BaseTool` contracts before you register:

```bash
trase-os-sdk validate dosage_agent.textproto \
    --with-local-tools=dosage_calculator_tool.py
```

`validate` checks workflow structure and custom tool schemas locally. Platform tool names are validated server-side when you call `create-workflow`.

Full structural validation (dangling edges, condition synthesis, agent sub-graph expansion) runs through the Java `validate_workflow` binary when `TRASE_WORKFLOW_VALIDATOR` points at a build of `@trase_platform//workflow_service:validate_workflow`. Without it, proto and tool checks still run; a warning explains how to enable the compiler.

### 2. Run the agent

Trigger a single run by `definitionId`. The CLI prints the Workflow Studio UI link up top, streams `[node:...]` and `[status]` events to stdout so you can see which step is running or finished, prints the Studio link again at the end, and exits with code `0` on `COMPLETED` / code `2` on any other terminal status (so CI can react). Node events always appear before the status-change line on the same poll tick, so a script that stops reading on `COMPLETED` will not miss any final node output. For deeper inspection of payloads, LLM transcripts, and the node graph, use the Studio UI.

A run can stay `RUNNING` for a long time while an activity underneath it silently fails and retries — Temporal only flips the top-level status once the activity's own retry budget is exhausted, so a bare `[status] RUNNING` line can otherwise sit there giving no feedback. To surface that, the stream also emits:

- `[activity:<type>] retrying (attempt N): <reason>` whenever a pending activity's attempt count or failure message advances.
- `[activity:<type>] stalled: no worker has picked this up yet` the first time an activity is flagged as stuck waiting for a worker.

If the run ends `FAILED` or `TIMED_OUT`, or never reaches a terminal status before `run_workflow`'s `poll_timeout_seconds` elapses, the raised `TimeoutError` / `RuntimeError` message includes a `Pending activities: ...` suffix built from the same data, and the CLI's final summary prints it as its own line below `Final status: ...`. The detail comes from everything seen pending across the whole poll loop, not just the last response — an activity that permanently exhausts its retries drops out of Temporal's live pending-activities list the instant that happens, so by the time a run reports `FAILED` the causal activity is already gone from a single snapshot; tracking across polls is what lets the diagnostic still name it.

The diagnostic is omitted for `CANCELED` and `TERMINATED` runs even if pending-activity data was seen — those are user/operator-initiated stops, not activity failures, and a just-stopped run can transiently still report a stale pending activity, so showing it there would imply a cause that isn't real.

You can also trigger the same run from the Workflow Studio UI directly — open the workflow's Studio URL (see the create section above) and hit Run there. The CLI's `--query` / `--files` / `--input` inputs map onto the same fields the UI sends; the resulting run shows up in both places.

#### Via CLI

Send a user message and/or attach files (same shapes the web UI sends):

```bash
# Just a message
trase-os-sdk run-workflow "$id" --query "Who invented the World Wide Web?"

# With attachments (uploads each file, sets is_file_refs=true)
trase-os-sdk run-workflow "$id" --query "Summarize this" --files report.pdf

# Composed: object-shaped base + user message + uploads
trase-os-sdk run-workflow "$id" \
    --input '{"locale":"en-US"}' \
    --query "Translate the attachment" \
    --files src.md --files glossary.csv
```

`--query` becomes `{"user_message": "..."}`. `--files` uploads each file via `POST /uploads`, splices the returned tokens into `uploaded_files`, and sets `?is_file_refs=true`. `--input` provides the base body — JSON objects pass through verbatim; scalars / plain text wrap as `user_message`. All three are independent and combine.

> **Heads up** — `--files` only uploads. Your agent still needs a tool that can READ those files. The upload pipeline puts the file in the run's artifact namespace and rewrites `uploaded_files` from upload tokens to plain filenames (e.g. `["report.pdf"]`), but the LLM can't see the bytes by itself. Today the only built-in reader is `extract_text_from_pdf` (PDF only) — add it to your `AgentStep.tool` list and tell the prompt to call it with the filenames from `uploaded_files`. For non-PDF formats (`.txt`, `.md`, `.csv`, …) you currently need to write your own local tool and run it with `--with-local-tools` (see the Create a custom tool section below). Symptom when this is missing: the agent replies "I do not have the ability to access uploaded attachments."

Minimal PDF-reading agent:

```bash
id=$(trase-os-sdk create-workflow - <<'EOF'
name: "pdf-reader"
step: {
  id: "reader"
  agent: {
    prompt: "When a PDF is attached, call extract_text_from_pdf with the filenames from `uploaded_files`, then summarize."
    tool: { tool_name: "extract_text_from_pdf" }
    tool: { tool_name: "final_answer" exit_loop: true }
    max_iterations: 4
  }
}
EOF
)

trase-os-sdk run-workflow "$id" --query "Summarize this PDF" --files report.pdf
```

#### Via Python

For scripted control (CI runs, batched triggers, custom output handling), use `run_workflow` — one call that triggers, waits, and returns a `WorkflowRun` with the resolved node output plus the full typed run response.

Passing a query: use `inputs={"user_message": "your question"}`. This is the Python equivalent of `--query "your question"` on the CLI. Additional fields are passed through verbatim, just like combining `--input` and `--query`:

```python
# Simple query
inputs = {"user_message": "Who invented the internet?"}

# Query with extra fields (same as --input '{"locale":"en-US"}' --query "...")
inputs = {"user_message": "Translate this", "locale": "en-US"}
```

```python
from trase_os_sdk.runs import run_workflow
from trase_os_sdk.workflows import workflow_client

with workflow_client() as client:
    run = run_workflow(
        client=client,
        definition_id="<your-definition-id>",        # paste the id from step 1
        inputs={"user_message": "Who invented the internet?"},
        verbose=True,                  # stream [status] / [node:...] events to stdout
    )

print(run.workflow_id)         # Temporal workflow run ID
print(run.studio_run_url)      # Workflow Studio URL for this run
print(run.output)              # dict[str, NodeOutput] keyed by terminal node ID
print(run.response.status)     # e.g. "WORKFLOW_EXECUTION_STATUS_COMPLETED"
print(run.response.start_time) # ISO-8601 start timestamp
print(run.response.close_time) # ISO-8601 close timestamp
print(run.response.nodes)      # dict[str, NodeState] of node execution state keyed by node ID

# Typical single-terminal workflow (e.g. final_answer):
for node_id, node_output in run.output.items():
    if node_output.error:
        print(f"{node_id}: resolution failed — {node_output.error}")
    else:
        print(f"{node_id}: {node_output.value}")
```

On trigger, `run_workflow` prints a `Studio: <url>` line to stderr so you can open the run in Workflow Studio while it executes. Pass `studio_url=` to point at a different cluster (e.g. dev).

`run.output` is a `dict[str, NodeOutput]` — resolved payloads for the workflow's terminal outputs that actually ran. One entry is typical; branching workflows may return several. Use `.value` for the payload and `.error` when resolution failed.

`inputs` is optional for workflows that need no trigger payload.

For lower-level control — step-by-step trigger / wait / payload resolution, or building a Workflow proto in Python from scratch — see **Build and run an agent entirely in Python** in the advanced guide.

### 3. Evaluate a workflow

Run an evaluation from code (MLflow-backed by default):

```bash
pip install "trase-os-sdk[evals]"
```

```python
from typing import Any
from trase_os_sdk.evals import (
    Dataset,
    EvalCase,
    EvalDefinition,
    PassCriteria,
    Scorer,
    evaluate,
)

def contains_answer(actual: Any, expected: Any) -> float:
    if actual is None or expected is None:
        return 0.0
    return 1.0 if str(expected).lower() in str(actual).lower() else 0.0

definition = EvalDefinition(
    name="research-agent-regression",
    workflow_definition_id="<your-definition-id>",
    dataset=Dataset(
        cases=[
            EvalCase(
                id="speed-of-light",
                inputs={"user_message": "What is the speed of light?"},
                expected_output="299,792,458",
            ),
        ],
    ),
    pass_criteria=PassCriteria(max_failed_cases=0),
)

summary = evaluate(definition, [Scorer(scorer=contains_answer, pass_threshold=1.0)])
print(summary.verdict)  # PASSED | FAILED | ERROR
```

Full user guide (datasets, CLI dataset publishing, scoring options, HIL, and bring-your-own-framework): Run an eval.

### 4. Update an agent

Iterate on the textproto, then push the new version. The CLI handles the unpublish → PUT → republish dance so the next `run-workflow "$id"` sees the new definition immediately:

```bash
trase-os-sdk update-workflow "$id" research-agent.textproto
# or
trase-os-sdk update-workflow "$id" - <<'EOF'
name: "research-agent"
step { ... }
EOF
```

### 5. Delete an agent

Tear it down when you're done. The CLI handles unpublish-then-delete and prompts to confirm (skip with `--yes` for scripts / CI):

```bash
trase-os-sdk delete-workflow "$id" --yes
```

### 6. Manage skills (SKILL.md)

Skills are versioned markdown documents — a YAML frontmatter block (`name`, `description`) followed by a markdown body — that agents can pull into context at run time. A skill on disk is a directory containing a `SKILL.md` (V1+ bundles will add more resources to the same directory):

```bash
mkdir -p skills/summarize-contract
cat > skills/summarize-contract/SKILL.md <<'EOF'
---
name: summarize-contract
description: Summarize a legal contract into parties, key terms, and obligations.
---

# Summarize Contract

1. Identify the parties and effective date.
2. Extract obligations, payment terms, and termination clauses.
3. Emit a bullet-point summary.
EOF
```

Register it. The bare `skillId` is the only line on stdout (the friendly summary goes to stderr), so command substitution captures it cleanly:

```bash
skill_id=$(trase-os-sdk create-skill ./skills/summarize-contract/)

# Or register every skill directory under a root (any depth) —
# same --dir convention as run-tool; repeatable, combinable with SOURCE:
trase-os-sdk create-skill --dir ./skills/
```

Re-running `create-skill` with the same frontmatter `name` bumps the version on the same `skillId` — there is no separate update command. Re-uploading byte-identical content is an idempotent no-op (the server returns the current version without writing a new one), so a CI step that pushes all skills on every deploy never burns version numbers.

Inspect, round-trip, and delete — `get-skill` / `delete-skill` accept the skill's name or its `skillId`:

```bash
trase-os-sdk list-skills                        # table; --json for raw output
trase-os-sdk get-skill summarize-contract       # metadata header + full SKILL.md

# --version fetches a specific historical version instead of the current one:
trase-os-sdk get-skill summarize-contract --version 1

# --body-only prints the stored document byte-identical to what was
# uploaded — redirect it, edit, and re-run create-skill to publish v2:
trase-os-sdk get-skill summarize-contract --body-only > skills/summarize-contract/SKILL.md

trase-os-sdk delete-skill summarize-contract    # prompts; add --yes for scripts
```

Deletion is a soft-delete: version rows are preserved server-side for audit, and re-creating the same name later starts a fresh skill at v1. (Agent runtime consumption — the skills step extension in workflow textprotos — ships separately from these management commands.)

For programmatic use, the same operations are exposed as helpers in `trase_os_sdk.skills`:

```python
from pathlib import Path

from trase_os_sdk.skills import register_skill_from_directory, register_skills_from_root
from trase_os_sdk.workflows import workflow_client

with workflow_client() as client:
    result = register_skill_from_directory(client, Path("skills/summarize-contract"))
    print(result["skillId"], result["versionNumber"])
```

## Create a custom tool

Write a `BaseTool` subclass — one Pydantic `BaseModel` for the inputs, one for the structured output, three class attributes, and one `forward(...)` method. The input model is the single source of truth for the parameters your tool exposes to the LLM (field names + types + descriptions feed the function-call schema directly). The output model is JSON-serialized by `LocalToolActivity` before being handed back to the agent loop, so the LLM observation is structured JSON rather than a free-text sentence.

Example: a clinical dosage calculator that turns a weight-based order into a draw volume:

```python
# dosage_calculator_tool.py
from __future__ import annotations

from typing import ClassVar

from pydantic import BaseModel, Field
from trase_os_sdk.tools import BaseTool


class DosageInputs(BaseModel):
    """Parameters the LLM picks for a single dosage calculation."""

    patient_weight_kg: float = Field(
        description="Patient weight in kilograms.",
        gt=0,
    )
    target_dose_mg_per_kg: float = Field(
        description="Prescribed dose per kg of body weight, in mg/kg.",
        gt=0,
    )
    medicine_concentration_mg_per_ml: float = Field(
        description="Medication concentration in mg per mL of liquid.",
        gt=0,
    )


class DosageResult(BaseModel):
    """Structured dosage calculation: dose (mg), volume (mL), and a clinician-facing summary."""

    dose_mg: float = Field(description="Total dose to administer, in mg.")
    volume_ml: float = Field(description="Volume to draw, in mL.")
    patient_weight_kg: float = Field(description="Echo of the input weight, in kg.")
    target_dose_mg_per_kg: float = Field(description="Echo of the input dose, in mg/kg.")
    medicine_concentration_mg_per_ml: float = Field(
        description="Echo of the input concentration, in mg/mL.",
    )
    instructions: str = Field(
        description="Human-readable summary suitable for direct display to a clinician.",
    )


class DosageCalculator(BaseTool):
    """Compute the liquid volume (mL) to administer for a weight-based dose."""

    name: ClassVar[str] = "DosageCalculator"
    description: ClassVar[str] = (
        "Compute the liquid volume in mL to administer for a weight-based "
        "medication order. Returns a DosageResult JSON object with dose_mg, "
        "volume_ml, and a human-readable instructions sentence."
    )
    pydantic_inputs: ClassVar[type[BaseModel]] = DosageInputs
    output_type: ClassVar[str] = "object"
    output_schema: ClassVar[dict] = DosageResult.model_json_schema()

    def forward(  # noqa: PLR6301  # contract: BaseTool.forward is an instance method
        self,
        patient_weight_kg: float,
        target_dose_mg_per_kg: float,
        medicine_concentration_mg_per_ml: float,
    ) -> DosageResult:
        """Return a structured :class:`DosageResult` covering dose, volume, and instructions."""
        dose_mg = patient_weight_kg * target_dose_mg_per_kg
        volume_ml = dose_mg / medicine_concentration_mg_per_ml
        return DosageResult(
            dose_mg=dose_mg,
            volume_ml=volume_ml,
            patient_weight_kg=patient_weight_kg,
            target_dose_mg_per_kg=target_dose_mg_per_kg,
            medicine_concentration_mg_per_ml=medicine_concentration_mg_per_ml,
            instructions=(
                f"Administer {dose_mg:.2f} mg ({volume_ml:.2f} mL of "
                f"{medicine_concentration_mg_per_ml:g} mg/mL solution) "
                f"for a {patient_weight_kg:g} kg patient at "
                f"{target_dose_mg_per_kg:g} mg/kg."
            ),
        )
```

`forward` may return a `BaseModel` instance (serialized to JSON before the LLM sees it), a plain string, or any value `str(...)` can render. Returning a Pydantic model is preferred when the LLM needs to reason over individual fields downstream.

### Tool input schemas

The canonical descriptor for tool arguments is JSON Schema (draft-2020-12) — the same format the platform tool catalog stores in `inputSchema`. There are two ways to author it:

1. `pydantic_inputs = MyModel` (shown above) — convenience sugar. The SDK derives the canonical schema via `MyModel.model_json_schema()` and keeps it, untouched, on `tool.input_schema`.
2. `input_schema = {...}` — declare the JSON Schema object directly (must be an object schema with a `properties` map). Takes precedence when both are set.

Either way, `forward()`'s parameter names must match the schema's top-level property names.

The canonical schema stays honest — unions (`anyOf`), nested-model references (`$ref`/`$defs`), and default values are preserved on `tool.input_schema`. Provider-specific workarounds are applied only at the LLM boundary, when `to_function_call_descriptor()` builds the function-calling payload:

- `$ref`/`$defs` are inlined (Gemini rejects them); self-referential models degrade to a bare object at the recursion point.
- `anyOf` is collapsed: `Optional[X]` becomes the single type marked optional; other unions collapse best-effort to their richest member.
- Properties with a default, or omitted from `required`, are treated as optional (LLMs conflate "has a default" with "optional") and the default value is dropped from the provider payload.

If your tool's contract depends on a union or a recursive structure, the full fidelity is retained in `tool.input_schema` (what the catalog sees); only the per-provider function descriptor is simplified.

Serve it from your laptop in one terminal:

```bash
trase-os-sdk run-tool dosage_calculator_tool.py
```

Only one `run-tool` is allowed per machine + login at a time — a second invocation aborts and prints the pid, worker file(s), and uptime of the holder so you know which terminal to switch to. Pass `--force` to override (rare; only for intentional contention testing).

To serve tools from several files at once, pass them all to the same `run-tool` invocation — there's still one poller per machine, but the set of tools it serves can span multiple files:

```bash
trase-os-sdk run-tool dosage_calculator_tool.py glucose_calculator_tool.py
```

If your tools live in a directory, use `--dir` instead of listing files individually. `--dir` searches recursively, so files in subdirectories (e.g. `./my_tools/internet/wikipedia/retrieve_page.py`) are picked up automatically. Repeat the flag to include multiple directories:

```bash
trase-os-sdk run-tool --dir ./my_tools
trase-os-sdk run-tool --dir ./my_tools --dir ./more_tools
```

Tool names must be unique across the merged set; a duplicate is rejected at startup with both source files named in the error message.

Create a workflow that references the tool, and route the tool to your local worker by passing the same file via `--with-local-tools`. The CLI patches matching `AgentTool` entries in the workflow to `is_remote=true` and inlines the OpenAI function-call schema, so the patched definition routes every `DosageCalculator` call back to your laptop:

```bash
id=$(trase-os-sdk create-workflow dosage_agent.textproto \
    --with-local-tools=dosage_calculator_tool.py)
trase-os-sdk run-workflow "$id" \
    --query "12kg pediatric patient, ibuprofen 10mg/kg, 100mg/5mL suspension. How much do I draw?"
```

`--with-local-tools` is repeatable — pass it once per file when an agent uses tools spread across multiple Python files:

```bash
id=$(trase-os-sdk create-workflow multi_tool_agent.textproto \
    --with-local-tools=dosage_calculator_tool.py \
    --with-local-tools=glucose_calculator_tool.py)
```

Make sure the `run-tool` invocation serves the same set of files — otherwise calls to a locally-routed tool you forgot to load will park server-side waiting for a worker that never claims them.

`dosage_agent.textproto`:

```textproto
name: "dosage-helper"
step {
  id: "dosage_helper"
  agent {
    prompt: "You are a clinical dosage helper. Extract the patient weight (kg), the prescribed dose (mg/kg), and the medicine concentration (mg/mL) from the user's question, then call the DosageCalculator tool. Pass its return value VERBATIM to final_answer."
    tool { tool_name: "DosageCalculator" }
    tool { tool_name: "final_answer" exit_loop: true }
    max_iterations: 4
  }
}
```

Any tool the workflow references that isn't in any of the `--with-local-tools` files continues to run server-side as usual, so you can route a subset of tools to your laptop while everything else stays on the cloud worker fleet.

Working examples live under `python/examples/` — see `python/examples/README.md` for the complete walk-through.

## Detailed user guide

### Workflows that don't start with an agent

When the first step of a workflow consumes structured input directly (e.g. an ETL pipeline whose first activity expects `{"source": "...", "limit": 10}`), use `--input` to send the body as-is:

```bash
trase-os-sdk run-workflow "$id" --input '{"source":"s3://bucket/key","limit":10}'
```

Object-shaped JSON passes through unchanged. Scalars and non-JSON text wrap as `{"user_message": "..."}`. Text starting with `{` / `[` that fails to parse is rejected so typos surface immediately instead of being silently sent as a string.

### Targeting non-prod environments

Every command takes the same environment overrides; defaults point at the Trase prod cluster:

| flag | env var | default |
|------|---------|---------|
| `--keycloak-url` | `TRASE_KEYCLOAK_URL` | `https://keycloak.trasesystems.com/realms/trase-os-prod` |
| `--workflow-service-url` | `TRASE_WORKFLOW_SERVICE_URL` | `https://api.os.trase.ai` |
| `--studio-url` | `TRASE_WORKFLOW_STUDIO_URL` | `https://os.trase.ai` |

To switch environments, export all three variables first, so that every subsequent command (`login`, `run-tool`, `run-workflow`, etc.) picks them up automatically:

```bash
export TRASE_KEYCLOAK_URL=https://keycloak.trasesystems.com/realms/trase-dev
export TRASE_WORKFLOW_SERVICE_URL=https://gcp-dev-gateway.trasesystems.com
export TRASE_WORKFLOW_STUDIO_URL=https://dev.workflows.trase.ai
trase-os-sdk login
```

| Environment | `TRASE_KEYCLOAK_URL` | `TRASE_WORKFLOW_SERVICE_URL` | `TRASE_WORKFLOW_STUDIO_URL` |
|-------------|----------------------|------------------------------|------------------------------|
| dev | `https://keycloak.trasesystems.com/realms/trase-dev` | `https://gcp-dev-gateway.trasesystems.com` | `https://dev.workflows.trase.ai` |
| prod | `https://keycloak.trasesystems.com/realms/trase-os-prod` | `https://api.os.trase.ai` | `https://os.trase.ai` |

### CLI command reference

```
trase-os-sdk login                          # OAuth, one-time per environment
trase-os-sdk validate        <SOURCE>       # offline structure + custom tool checks (no auth)
                             [--with-local-tools=PATH ...]  # repeatable
                             [--skip-dsl-compile]
                             [--validator-bin PATH]  # or TRASE_WORKFLOW_VALIDATOR
trase-os-sdk create-workflow <SOURCE>       # SOURCE = path | -  (stdin textproto)
                             [--with-local-tools=PATH ...]  # repeatable
trase-os-sdk run-workflow    <DEFINITION_ID>
                             [--query ...] [--files ...] [--input ...]
trase-os-sdk update-workflow <DEFINITION_ID> <SOURCE>
                             [--with-local-tools=PATH ...]  # repeatable
trase-os-sdk delete-workflow <DEFINITION_ID> [--yes]
trase-os-sdk create-skill    [<SOURCE>]     # SOURCE = skill dir (uploads its SKILL.md) | .md path | -
                             [--dir <root>] # register every dir under root containing SKILL.md (repeatable)
trase-os-sdk list-skills     [--json]
trase-os-sdk get-skill       <NAME_OR_ID>   [--version N]  # default: current version
                             [--json | --body-only]
trase-os-sdk delete-skill    <NAME_OR_ID>   [--yes]
trase-os-sdk create-secret   <NAME> [-]     # value from stdin (-), a file, or a hidden prompt
                             [--from-file PATH]  # sent byte for byte; no newline stripping
trase-os-sdk get-secret      <NAME>         # name + version only; never the value
trase-os-sdk delete-secret   <NAME>         [--yes]   # removes every version
trase-os-sdk run-tool        <my_tool.py> [<other_tool.py> ...]   # Local activity poll loop
                             [--dir <dir>]  # recursively load all .py files from a directory (repeatable)
                             [--force]      # bypass single-runner-per-machine guard
trase-os-sdk publish-dataset    [<DATASET_FILE> | --from-hf REPO]
                             --name NAME --workflow DEFINITION_ID
                             [--hf-config ...] [--hf-split ...]
                             [--hf-expected-column ...] [--hf-max-records N]
```

All commands support `--help` for the full option set, and the top-level `-v` / `--verbose` flag re-enables httpx request logs + DEBUG-level SDK logs (off by default to keep run output readable).

## Advanced guide

The platform ships a library of server-side tools and step features beyond the basic agent loop. The next few patterns (multi-step chaining, RAG, guardrails) are pure textproto, no custom `BaseTool` required: paste them into `create-workflow -`, supply a question via `--query`, and run. The last one (driving everything from Python) is its own thing — see that section for details.

### Multi-step agent chain

Every example so far is a single step. Real workflows often chain several — a step declares its upstream dependencies inline via `edge { input { from: "<upstream_id>" ... } }`, and this works the same way whether the upstream and downstream steps are TOOL, COMPLETION, or AGENT. To pull an upstream step's output into a downstream step's prompt, name the edge's input and reference `${name}` (or `${name.field}` for one key of a structured payload) in the prompt — `${name}` alone renders the whole upstream payload as a string.

Below, a researcher agent drafts raw findings and calls `final_answer` with a rough internal-only draft. A second agent, writer, declares a named edge on researcher's output and pulls it into its own prompt via `${research}`, then polishes it into a final, reader-facing answer:

```bash
id=$(trase-os-sdk create-workflow - <<'EOF'
name: "multi-step-research-writer"
step: {
  id: "researcher"
  agent: {
    prompt: "You are a research assistant. Use these tools to gather facts that answer the user's question, then call final_answer with your raw findings. Rough notes and bullet points are fine — this draft is for internal use only."
    tool: { tool_name: "wikipedia_page_title_search" }
    tool: { tool_name: "wikipedia_page_content" }
    tool: { tool_name: "academic_metadata" }
    tool: {
      tool_name: "final_answer"
      description: "Call this with your raw research notes when you are done gathering facts."
      exit_loop: true
    }
    max_iterations: 12
  }
}
step: {
  id: "writer"
  edge: { input: { from: "researcher" name: "research" } }
  agent: {
    prompt: "You are an editor. Rewrite the raw research notes below into a polished, well-organized answer (2-3 short paragraphs) for a general reader, then call final_answer with the polished text.\n\nRaw research notes:\n${research}"
    tool: {
      tool_name: "final_answer"
      description: "Call this with the polished, reader-facing answer."
      exit_loop: true
    }
    max_iterations: 4
  }
}
EOF
)

trase-os-sdk run-workflow "$id" --query "Who invented the World Wide Web, and when?"
```

`run-workflow` streams `[node:...]` events for both steps in order — researcher first, then writer. The writer step's `final_answer` call is the last event, and is what `run.output` resolves to if you pass `output_node="writer__tool__final_answer"` to the Python `run_workflow` helper (see step 2 above).

A step can declare more than one `edge { input { from: ... } }` bundle to fan in from multiple upstream steps, or gate activation on a `condition {}` over the hydrated inputs — this is also how retry loops, OR-activation, and conditional fan-in are expressed at the DSL level. See the workflow DSL reference (or ping the platform team) for the complete edge/condition grammar.

### Retrieval-augmented Q&A (`rag_retrieve_and_generate`)

The `rag_retrieve_and_generate` tool runs a grounded web search and synthesizes a cited answer in a single LLM call. Wiring it to the `vertex_web_search` engine uses Gemini + Vertex grounding tools (`google_search` + `urlContext`) — no vector store, no chunking, no ingestion step. Citations come back as `[N]` inline markers plus a **References** block.

```bash
id=$(trase-os-sdk create-workflow - <<'EOF'
name: "vertex-web-search-qa"
step: {
  id: "qa_agent"
  agent: {
    prompt: "You are a research assistant backed by live web search. "
            "Follow this exact sequence for every user question:\n"
            "  1. Call rag_retrieve_and_generate with the user's question. "
            "It performs grounded web search via Gemini + Vertex (google_search "
            "and urlContext) and returns an answer with [N] inline citations and "
            "a **References** block of source URLs.\n"
            "  2. Call final_answer with the returned text VERBATIM — do not "
            "reformat, summarise, or strip the citation markers or References "
            "block. Preserve every [N] marker and URL exactly as produced by "
            "the tool."

    tool: {
      tool_name: "rag_retrieve_and_generate"
      description: "Grounded web search + cited answer in one call. Uses Gemini + Vertex grounding tools (google_search + urlContext); no vector store. Returns an answer with [N] inline citations and a References block of source URLs."
      config: { key: "query__engine"          value: "vertex_web_search" }
      config: { key: "generate__engine"       value: "vertex_web_search" }
      config: { key: "generate__llm__model"   value: "vertex_ai/gemini-2.5-flash" }
    }

    tool: {
      tool_name: "final_answer"
      description: "Submit the cited answer to the user verbatim and exit the loop."
      exit_loop: true
    }

    max_iterations: 6
  }
}
EOF
)

trase-os-sdk run-workflow "$id" --query "Who invented the World Wide Web, and when?"
```

The same `rag_retrieve_and_generate` tool also fronts a pgvector engine for document Q&A over your own corpus — swap `query__engine` / `generate__engine` to `rerank`, add a `rag_ingest` tool to the agent, and pass `--files` on `run-workflow` to seed the index. Ping the platform team for the full RAG cookbook.

### Guardrails (PII redaction, prompt-injection blocking, length limits)

Any `CompletionStep` or `AgentStep` accepts a `guardrail_settings` block. The simplest form names one of the server-side policies (`trase_production_guardrails` is the production default — covers PII redaction, prompt-injection detection, and output length checks); you can layer inline overrides on top for per-step tuning.

```bash
id=$(trase-os-sdk create-workflow - <<'EOF'
name: "guardrails-pii-redaction"
step: {
  id: "summarize"
  completion: {
    prompt: "Summarize the user's message in one sentence. Plain text, no markdown."
    guardrail_settings: { enabled: true policy: "trase_production_guardrails" }
    session_mode: "ISOLATED"
  }
}
EOF
)

trase-os-sdk run-workflow "$id" \
    --query "My SSN is 123-45-6789 and my email is alice@example.com — can you help me draft a follow-up?"
```

The `PIIRedactionGuardrail` runs in the pre phase and rewrites the message before it reaches the LLM, replacing the SSN and email with `[US_SSN]` / `[EMAIL]` tokens (the exact replacement is controlled by `redaction_format` in the policy YAML). On an `AgentStep` the same block applies to the ReAct `__think` node, so every loop iteration runs the full pre/post pipeline — prompt-injection attempts inside the agent loop are blocked the same way they would be on a single completion.

For finer control, drop the `policy` field and declare each guardrail inline — `enabled: true` adds a guardrail to the active set, `enabled: false` removes one, and sibling fields (e.g. `redaction_format`, `max_length`, `ttl_seconds`) override the policy YAML field-by-field.

### Build and run an agent entirely in Python

When the textproto file feels like a detour — programmatic agent construction, CI / batched triggers, custom streaming output — build the Workflow proto directly and drive the workflow_service via the same lifecycle helpers the CLI uses:

```python
from uuid import UUID

from trase_os_sdk.cli.lifecycle.lifecycle import create_workflow_definition
from trase_os_sdk.runs import DEFAULT_STUDIO_URL, stream_run_status, studio_run_url
from trase_os_sdk.clients.workflow_service.api.workflow_execution_controller import get_run
from trase_os_sdk.clients.workflow_service.api.workflow_lifecycle_controller import trigger_workflow
from trase_os_sdk.clients.workflow_service.models.trigger_workflow_body import TriggerWorkflowBody
from trase_os_sdk.proto.workflow_pb2 import AgentStep, AgentTool, Step, Workflow
from trase_os_sdk.workflows import workflow_client


workflow = Workflow(
    name="jg-research-agent-py",
    step=[
        Step(
            id="research_agent",
            agent=AgentStep(
                prompt="You are a research assistant. Use the tools to answer the user's question, then call final_answer.",
                tool=[
                    AgentTool(tool_name="wikipedia_page_title_search"),
                    AgentTool(tool_name="wikipedia_page_content"),
                    AgentTool(tool_name="final_answer", exit_loop=True),
                ],
                max_iterations=6,
            ),
        ),
    ],
)

# The generated client expects a TriggerWorkflowBody (an attrs class with
# an open-ended ``additional_properties`` dict), NOT a raw dict — passing
# a dict would AttributeError on the client's ``body.to_dict()`` call.
trigger_body = TriggerWorkflowBody()
trigger_body["user_message"] = "Who invented the World Wide Web, and when?"

with workflow_client() as client:
    definition_id = create_workflow_definition(client=client, workflow=workflow)
    workflow_id = trigger_workflow.sync(
        client=client,
        definition_id=UUID(definition_id),
        body=trigger_body,
    ).workflow_id
    print(f"Studio: {studio_run_url(DEFAULT_STUDIO_URL, definition_id, workflow_id)}")
    stream_run_status(
        fetch_run=lambda: get_run.sync(client=client, workflow_id=workflow_id).to_dict(),
        poll_interval_seconds=2.0,
        echo=print,
    )
```

`create_workflow_definition` handles register → publish (idempotent on re-runs). `update_workflow_definition` and `delete_workflow_definition` live in the same module for the rest of the lifecycle. Everything else the CLI does is one of the generated endpoints under `trase_os_sdk.clients.workflow_service.api.*` — `list_definitions`, `list_runs`, `signal_workflow`, `get_payload`, etc. Each exposes `.sync(...)` and `.asyncio(...)` variants. A runnable copy of this script lives at `python/examples/simple_remote_agent.py`.

## Caveats / known issues

1. **Never put secrets in node `config { key: ... value: ... }` blocks.** Node configs are stored verbatim inside the workflow definition. Treat every `value:` in a config as public. Where the secret should actually live:
   - **Local tools** (your `BaseTool` subclasses run via `run-tool`): read from your process env inside `forward()` (`api_key = os.environ["MY_TOOL_API_KEY"]`), loaded from a `.env` file via `python-dotenv` or exported in your shell. Bare hardcoded literals are tolerable for a quick prototype but do not commit them — your local tool file is just a regular Python module, the usual git-secrets / pre-commit hygiene applies. A first-class `secret:` field for node configs (server looks up the value at run time, the textproto only stores the reference) is on the roadmap; until it lands, the rule above is absolute.

2. **Shared dev environment.** The dev cluster is a shared playground. Try not to step on coworkers' resources — namespace your workflow `name` with your initials (e.g. `jg-research-agent`), tear down definitions you no longer need with `delete-workflow`, and avoid triggering long-running runs in the middle of someone else's demo. Local tools are NOT a shared-environment hazard, though: your `run-tool` worker only picks up activities from runs you triggered (rows are scoped to your identity server-side), so a coworker triggering the same definition will never dispatch a tool call to your laptop.

3. **Refresh tokens are per-environment.** `trase-os-sdk login` overwrites the cached token, so logging into prod after dev means you'll need to log back into dev before targeting it again.

4. **`--with-local-tools` is a create / update-time decision.** The patched textproto is what gets persisted, so a definition created with `--with-local-tools` permanently routes those tool calls to whoever's running `run-tool` against the same name. Create a separate definition (without the flag) if you want a "stock" version.

5. **Headless environments** (SSH / devcontainer / CI / containers) are supported via credential injection. `trase-os-sdk login` itself needs a browser, so run it once on a browser machine and inject the resulting `auth.json`, per the Headless / non-interactive use section.

6. **Pre-1.0 means pre-1.0.** The SDK is pre-1.0 and the surface can move between releases. Pin exact versions in CI (`@v0.1.0`, not `@main`), read `CHANGELOG.md` when bumping, and follow `VERSIONING.md` for semver and deprecations. Check your install with `trase-os-sdk --version`.

---

**Source:** https://github.com/TraseSystems/trase-os-sdk (private, internal)  
**Public docs:** https://trasesystems.github.io/trase-os-sdk/  
**Latest release:** v0.1.0
