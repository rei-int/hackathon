#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

if [[ -z "${NOTION_REVIEW_PARENT_PAGE_ID:-}" ]]; then
  echo "Set NOTION_REVIEW_PARENT_PAGE_ID in .env before running ingest_and_review." >&2
  echo "Create a parent page in Notion, share it with your integration, and paste its page id." >&2
fi

echo "Starting local tool worker (keep this terminal open)..."
echo "In another terminal, run the trase-os-sdk workflow commands below."

trase-os-sdk run-tool \
  tools/notion_tools.py \
  tools/storage_tools.py \
  tools/google_docs_tools.py \
  tools/email_draft_tools.py
