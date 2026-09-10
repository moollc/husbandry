#!/usr/bin/env bash
# Optional skill copy, not the machine bootstrap. Existing destinations are preserved.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
if [[ $# -ne 1 ]]; then
  echo "usage: bash install.sh <new skill directory>" >&2
  echo "For full setup, give this folder's AGENTS.md to your CLI or IDE agent." >&2
  exit 2
fi
if command -v python3 >/dev/null 2>&1; then
  exec python3 "$ROOT/scripts/bench.py" install-skill --dest "$1"
fi
if command -v python >/dev/null 2>&1; then
  exec python "$ROOT/scripts/bench.py" install-skill --dest "$1"
fi
if command -v py >/dev/null 2>&1; then
  exec py -3 "$ROOT/scripts/bench.py" install-skill --dest "$1"
fi
echo "Python 3.9+ is needed. Follow references/bootstrap.md." >&2
exit 1
