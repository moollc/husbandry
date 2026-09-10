#!/usr/bin/env bash
# Optional POSIX convenience wrapper. Primary interface: scripts/bench.py.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if command -v python3 >/dev/null 2>&1; then
  exec python3 "$SCRIPT_DIR/bench.py" identify "$@"
fi
if command -v python >/dev/null 2>&1; then
  exec python "$SCRIPT_DIR/bench.py" identify "$@"
fi
if command -v py >/dev/null 2>&1; then
  exec py -3 "$SCRIPT_DIR/bench.py" identify "$@"
fi
echo "Python 3.9+ is needed. The setup agent should follow references/bootstrap.md." >&2
exit 1
