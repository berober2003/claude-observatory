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
echo "$out" | grep -q "Where the money went" || { echo "FAIL: no summary section"; exit 1; }
echo "$out" | grep -q "What if you had used" && { echo "FAIL: what-if shown without the flag"; exit 1; }
nos="$("$tmp/v/bin/claude-observatory" --demo --no-summary)"
echo "$nos" | grep -q "Where the money went" && { echo "FAIL: --no-summary still shows summary"; exit 1; }
wi="$("$tmp/v/bin/claude-observatory" --demo --what-if claude-sonnet-5-5 --what-if claude-haiku-5-5)"
echo "$wi" | grep -q "What if you had used claude-sonnet-5-5" || { echo "FAIL: no sonnet what-if"; exit 1; }
echo "$wi" | grep -q "What if you had used claude-haiku-5-5" || { echo "FAIL: no haiku what-if"; exit 1; }
echo "$wi" | grep -q "Top sessions by savings" || { echo "FAIL: no savings table"; exit 1; }
echo "$wi" | grep -qF "Estimate: same tokens at the other model's price. A cheaper model may take more turns or fail on hard work." || { echo "FAIL: no caveat"; exit 1; }
"$tmp/v/bin/claude-observatory" --demo --what-if claude-nope 2>/dev/null && { echo "FAIL: unknown --what-if model should exit non-zero"; exit 1; } || true
"$tmp/v/bin/claude-observatory" --demo --redact --what-if claude-sonnet-5-5 --json | python3 -c '
import json, sys
rows = [json.loads(l) for l in sys.stdin]
rep = rows[-1]["report"]
sess = rows[:-1]
assert len(sess) > 10 and all("report" not in r for r in sess), "session rows"
assert len(rep["summary"]) >= 3, "summary sentences"
w = rep["what_if"][0]
actual = sum(r["cost"] for r in sess)
assert abs(w["actual_cost"] - actual) < 1e-6, "actual total"
assert 0 < w["what_if_cost"] < w["actual_cost"], "demo should show savings"
assert abs(w["saved"] - (w["actual_cost"] - w["what_if_cost"])) < 1e-6, "totals add up"
assert 0 < len(w["top_sessions"]) <= 10 and all(t["saved"] >= 0 for t in w["top_sessions"]), "top sessions"
assert all(t["project"].startswith("project-") for t in w["top_sessions"]), "redaction"
assert "Estimate: same tokens" in rep["caveat"], "caveat"
' || { echo "FAIL: json what-if"; exit 1; }
echo "PASS ($n demo sessions)"
