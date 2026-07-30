#!/usr/bin/env bash
# Shared shell helpers for pipeline scripts.

activate_project_env() {
  local root="$1"
  cd "$root"

  if [[ -f "$root/.env" ]]; then
    set -a
    # shellcheck disable=SC1091
    source "$root/.env"
    set +a
  fi

  if [[ -f "$root/.venv/bin/activate" ]]; then
    # shellcheck disable=SC1091
    source "$root/.venv/bin/activate"
  fi

  if ! command -v trase-os-sdk >/dev/null 2>&1; then
    echo "trase-os-sdk not found in PATH." >&2
    echo "Run ./scripts/setup_local.sh first (expects sibling ../trase-os-sdk)." >&2
    exit 1
  fi
}
