#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck disable=SC1091
source "$ROOT/scripts/_activate_env.sh"
activate_project_env "$ROOT"

LOCAL_TOOLS=(
  "--with-local-tools=tools/notion_tools.py"
  "--with-local-tools=tools/storage_tools.py"
  "--with-local-tools=tools/google_docs_tools.py"
  "--with-local-tools=tools/email_draft_tools.py"
)

DEFINITION_ID="${DEFINITION_ID:-}"

create_workflow() {
  trase-os-sdk create-workflow workflows/content_pipeline.textproto "${LOCAL_TOOLS[@]}"
}

validate_workflow() {
  trase-os-sdk validate workflows/content_pipeline.textproto "${LOCAL_TOOLS[@]}"
}

run_ingest() {
  local source_type="${1:-notion}"
  local source_ref="${2:?source_ref required}"
  local source_title="${3:-Untitled source}"
  local id="${DEFINITION_ID:?Set DEFINITION_ID or pass after create-workflow}"
  trase-os-sdk run-workflow "$id" --input "$(cat <<EOF
{
  "operation": "ingest_and_review",
  "source_type": "$source_type",
  "source_ref": "$source_ref",
  "source_title": "$source_title"
}
EOF
)"
}

run_create_draft() {
  local id="${DEFINITION_ID:?Set DEFINITION_ID or pass after create-workflow}"
  trase-os-sdk run-workflow "$id" --input '{"operation":"create_draft","subject":"Summary digest draft"}'
}

case "${1:-help}" in
  validate) validate_workflow ;;
  create) create_workflow ;;
  ingest) shift; run_ingest "$@" ;;
  draft) run_create_draft ;;
  help|*)
    cat <<'EOF'
Usage:
  ./scripts/run_pipeline.sh validate
  ./scripts/run_pipeline.sh create
  DEFINITION_ID=<id> ./scripts/run_pipeline.sh ingest notion <page_id> "My Doc Title"
  DEFINITION_ID=<id> ./scripts/run_pipeline.sh draft

Before running:
  1. ./scripts/setup_local.sh       (installs sibling ../trase-os-sdk into .venv)
  2. trase-os-sdk login
  3. ./scripts/run_tool_worker.sh   (separate terminal)
  4. Fill .env with NOTION_API_KEY and NOTION_REVIEW_PARENT_PAGE_ID
EOF
    ;;
esac
