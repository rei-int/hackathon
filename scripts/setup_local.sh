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

resolve_sdk_path() {
  if [[ -n "${TRASE_OS_SDK_PATH:-}" ]]; then
    echo "$TRASE_OS_SDK_PATH"
    return
  fi

  local candidates=(
    "$ROOT/../trase-os-sdk"
    "$ROOT/../TraseSystems/trase-os-sdk"
    "$ROOT/../trase-monorepo/trase-os-sdk"
  )

  for candidate in "${candidates[@]}"; do
    if [[ -d "$candidate/python" ]]; then
      echo "$candidate"
      return
    fi
  done

  echo "Could not find trase-os-sdk. Set TRASE_OS_SDK_PATH in .env to your local SDK checkout." >&2
  echo "Expected layout: Hackathon/hackathon (this repo) + Hackathon/trase-os-sdk (SDK repo)" >&2
  exit 1
}

SDK_ROOT="$(resolve_sdk_path)"
SDK_PYTHON="$SDK_ROOT/python"

if [[ ! -d "$SDK_PYTHON" ]]; then
  echo "Missing SDK python package at: $SDK_PYTHON" >&2
  exit 1
fi

echo "Using trase-os-sdk at: $SDK_ROOT"

if [[ ! -d .venv ]]; then
  python3 -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate

pip install --upgrade pip
pip install -r requirements.txt
pip install --upgrade -e "$SDK_PYTHON"

echo
echo "Setup complete."
echo "  trase-os-sdk: $(trase-os-sdk --version 2>/dev/null || echo installed)"
echo "  python:       $(python --version)"
echo
echo "Next:"
echo "  1. Copy .env.example to .env and fill secrets"
echo "  2. trase-os-sdk login"
echo "  3. Terminal 1: ./scripts/run_tool_worker.sh"
echo "  4. Terminal 2: ./scripts/run_pipeline.sh create"
