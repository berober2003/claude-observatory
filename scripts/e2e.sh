#!/usr/bin/env bash
# End-to-end check: install into a throwaway venv, run the real command on demo data.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
python3 -m venv "$tmp/v" && "$tmp/v/bin/pip" install -q "$here"
out="$("$tmp/v/bin/claude-observatory" --demo)"
echo "$out" | grep -q "Claude Observatory" || { echo "FAIL: no header"; exit 1; }
echo "$out" | grep -q "By model" || { echo "FAIL: no model table"; exit 1; }
n="$("$tmp/v/bin/claude-observatory" --demo --json | wc -l | tr -d ' ')"
[ "$n" -gt 10 ] || { echo "FAIL: json rows=$n"; exit 1; }
"$tmp/v/bin/claude-observatory" --projects-dir /nonexistent 2>/dev/null && { echo "FAIL: missing dir should exit non-zero"; exit 1; } || true
echo "PASS ($n demo sessions)"
