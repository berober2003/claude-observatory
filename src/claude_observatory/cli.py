import argparse
import json
import sys
import tempfile
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from . import __version__
from .demo import write_demo
from .parser import default_projects_dir, load_sessions
from .pricing import PRICING, price_for
from .whatif import CAVEAT, HAIKU, SONNET, summary_lines, what_if_result

BAR = "█"


def money(x):
    return "$%s" % format(x, ",.2f")


def human(n):
    for unit, size in (("B", 1e9), ("M", 1e6), ("k", 1e3)):
        if n >= size:
            return "%.1f%s" % (n / size, unit)
    return str(int(n))


def bar(value, top, width=24):
    if top <= 0:
        return ""
    return BAR * max(1 if value > 0 else 0, round(width * value / top))


def table(rows, headers):
    widths = [max(len(str(r[i])) for r in rows + [headers]) for i in range(len(headers))]
    def fmt(r):
        cells = []
        for i, c in enumerate(r):
            cells.append(str(c).ljust(widths[i]) if i == 0 else str(c).rjust(widths[i]))
        return "  " + "  ".join(cells)
    return [fmt(headers)] + [fmt(r) for r in rows]


def namer(redact):
    names = {}
    def ws(name):
        if not redact:
            return name
        return names.setdefault(name, "project-%d" % (len(names) + 1))
    return ws


def what_if_lines(res):
    L = ["What if you had used %s?" % res["model"]]
    pct = res["saved"] / res["actual_cost"] * 100 if res["actual_cost"] else 0
    L.append("  Actual %s   At %s %s   Saved %s (%.0f%%)" % (
        money(res["actual_cost"]), res["model"], money(res["what_if_cost"]), money(res["saved"]), pct))
    L.append("")
    if res["top_sessions"]:
        L.append("Top sessions by savings")
        rows = [(datetime.fromisoformat(r["started"]).astimezone().strftime("%m-%d %H:%M"),
                 r["project"], r["model"], r["turns"], money(r["actual_cost"]),
                 money(r["what_if_cost"]), money(r["saved"])) for r in res["top_sessions"]]
        L += table(rows, ("session", "project", "actual model", "turns", "actual", "what-if", "saved"))
    else:
        L.append("  No savings: every session is already on %s or a cheaper model." % res["model"])
    return L


def build_report(sessions, redact, days, targets=(), summary=True, ws=None):
    ws = ws or namer(redact)

    total = defaultdict(float)
    by_model = defaultdict(lambda: [0, 0, 0.0])
    by_ws = defaultdict(lambda: [0, 0, 0.0])
    by_day = defaultdict(float)
    tools = defaultdict(int)
    unpriced = 0
    for s in sessions:
        total["sessions"] += 1
        total["turns"] += s["turns"]
        for k, v in s["tokens"].items():
            total[k] += v
        total["cost"] += s["cost"]
        unpriced += s["unpriced_turns"]
        for name, (n, cost) in s["by_model"].items():
            m = by_model[name or "unknown"]
            m[0] += 1; m[1] += n; m[2] += cost
        w = by_ws[ws(s["workspace"])]
        w[0] += 1; w[1] += s["turns"]; w[2] += s["cost"]
        for day, cost in s["by_day"].items():
            by_day[datetime.fromisoformat(day).date()] += cost
        for t, n in s["tools"].items():
            tools[t] += n

    prompt_tokens = total["input"] + total["cache_read"] + total["cache_write"]
    hit = total["cache_read"] / prompt_tokens * 100 if prompt_tokens else 0
    L = []
    first = min(s["start"] for s in sessions).astimezone().date()
    last = max(s["start"] for s in sessions).astimezone().date()
    L.append("Claude Observatory  %s to %s" % (first, last))
    L.append("")
    L.append("  Sessions %d   Turns %s   Est. cost %s   Cache hit %.0f%%" % (
        total["sessions"], format(int(total["turns"]), ","), money(total["cost"]), hit))
    L.append("  Tokens   in %s   out %s   cache read %s   cache write %s" % (
        human(total["input"]), human(total["output"]), human(total["cache_read"]), human(total["cache_write"])))
    if unpriced:
        L.append("  %d turns used a model with no price in the table and are not in the cost." % unpriced)

    lines = summary_lines(sessions, money) if summary else []
    if lines:
        L.append("")
        L.append("Where the money went")
        L += ["  " + x for x in lines]
        if lines[-1].startswith("Running"):
            L.append("  " + CAVEAT)

    L.append("")
    L.append("Cost per day (last %d days)" % min(days, 14))
    today = datetime.now().astimezone().date()
    day_list = [today - timedelta(days=i) for i in range(min(days, 14) - 1, -1, -1)]
    top = max([by_day.get(d, 0) for d in day_list] + [0.0001])
    for d in day_list:
        c = by_day.get(d, 0)
        L.append("  %s  %s %s" % (d.strftime("%a %m-%d"), bar(c, top).ljust(24), money(c) if c else ""))

    L.append("")
    L.append("By model")
    rows = [(m, v[0], v[1], money(v[2])) for m, v in sorted(by_model.items(), key=lambda kv: -kv[1][2])]
    L += table(rows, ("model", "sessions", "turns", "est. cost"))

    L.append("")
    L.append("By project")
    rows = [(w, v[0], v[1], money(v[2])) for w, v in sorted(by_ws.items(), key=lambda kv: -kv[1][2])[:8]]
    L += table(rows, ("project", "sessions", "turns", "est. cost"))

    L.append("")
    L.append("Most expensive sessions")
    ranked = sorted(sessions, key=lambda s: -s["cost"])[:5]
    rows = [(s["start"].astimezone().strftime("%m-%d %H:%M"), ws(s["workspace"]), s["turns"],
             human(s["peak_context"]), money(s["cost"])) for s in ranked]
    L += table(rows, ("started", "project", "turns", "peak context", "est. cost"))

    long_ = [s for s in sessions if s["turns"] >= 60]
    if total["cost"] and long_:
        share = sum(s["cost"] for s in long_) / total["cost"] * 100
        L.append("")
        L.append("Long sessions")
        L.append("  %d of %d sessions ran 60+ turns and account for %.0f%% of cost." % (
            len(long_), len(sessions), share))
        L.append("  Context is re-read on every turn, so a fresh session is the cheapest fix.")

    if tools:
        L.append("")
        L.append("Top tools")
        top_t = sorted(tools.items(), key=lambda kv: -kv[1])[:6]
        mx = top_t[0][1]
        for name, n in top_t:
            label = name.split("__", 2)[-1] if name.startswith("mcp__") else name
            L.append("  %-22s %s %d" % (label[:22], bar(n, mx).ljust(24), n))
    for t in targets:
        L.append("")
        L += what_if_lines(what_if_result(sessions, t, ws))
    if targets:
        if unpriced:
            L.append("  %d turns on models with no price are left out of both sides." % unpriced)
        L.append("  " + CAVEAT)
    L.append("")
    L.append("Cost is an estimate at API list prices. Subscription plans are flat-fee.")
    return "\n".join(L)


def _run(argv=None):
    p = argparse.ArgumentParser(
        prog="claude-observatory",
        description="Session-level analytics for Claude Code. Reads local transcripts only; sends nothing anywhere.")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--days", type=int, default=30, help="only sessions active in the last N days (default 30)")
    p.add_argument("--projects-dir", help="transcript folder (default ~/.claude/projects, or $CLAUDE_CONFIG_DIR/projects)")
    p.add_argument("--json", action="store_true", help="print one JSON object per session instead of the report")
    p.add_argument("--redact", action="store_true", help="replace project names with project-1, project-2... (for screenshots)")
    p.add_argument("--pricing", help="JSON file of per-model prices to override the built-in table")
    p.add_argument("--what-if", dest="what_if", action="append", default=[], metavar="MODEL",
                   help="reprice every session at MODEL's rates (repeatable), e.g. --what-if claude-sonnet-5-5")
    p.add_argument("--no-summary", action="store_true", help="hide the 'Where the money went' section")
    p.add_argument("--demo", action="store_true", help="run on synthetic data instead of your transcripts")
    a = p.parse_args(argv)

    table_ = dict(PRICING)
    if a.pricing:
        try:
            with open(a.pricing) as fh:
                table_.update({k: tuple(float(x) for x in v) for k, v in json.load(fh).items()})
        except (OSError, ValueError, TypeError, AttributeError) as e:
            print("Could not read --pricing file %s: %s" % (a.pricing, e), file=sys.stderr)
            return 2

    targets = list(dict.fromkeys(a.what_if))
    for t in targets:
        if price_for(t, table_) is None:
            print("No price for --what-if model %s. Known models: %s" % (t, ", ".join(sorted(table_))), file=sys.stderr)
            return 2
    load_targets = list(dict.fromkeys(targets + [x for x in (SONNET, HAIKU) if price_for(x, table_)]))

    tmp = None
    if a.demo:
        tmp = tempfile.TemporaryDirectory()
        root = write_demo(tmp.name, days=a.days)
    else:
        root = a.projects_dir or default_projects_dir()
    from pathlib import Path
    if not Path(root).is_dir():
        print("No transcript folder at %s. Use Claude Code once, or pass --projects-dir." % root, file=sys.stderr)
        return 1
    since = datetime.now(timezone.utc) - timedelta(days=a.days)
    sessions, bad = load_sessions(root, table_, since, load_targets)
    if not sessions:
        print("No sessions found in the last %d days under %s. Try --days 365." % (a.days, root), file=sys.stderr)
        return 1
    if bad:
        print("Skipped %d unreadable transcript lines." % bad, file=sys.stderr)
    if a.json:
        ws = namer(a.redact)
        for s in sessions:
            row = dict(s, start=s["start"].isoformat(), end=s["end"].isoformat())
            row.pop("whatif")
            if a.redact:
                row.pop("workspace"), row.pop("slug")
            print(json.dumps(row))
        report = {}
        if not a.no_summary:
            report["summary"] = summary_lines(sessions, money)
        if targets:
            report["what_if"] = [what_if_result(sessions, t, ws) for t in targets]
            report["unpriced_turns"] = sum(s["unpriced_turns"] for s in sessions)
        if report:
            if targets or report.get("summary"):
                report["caveat"] = CAVEAT
            print(json.dumps({"report": report}))
    else:
        print(build_report(sessions, a.redact, a.days, targets, not a.no_summary))
    if tmp:
        tmp.cleanup()
    return 0


def main(argv=None):
    try:
        return _run(argv)
    except BrokenPipeError:  # e.g. piped into head
        try:
            sys.stdout = open(__import__("os").devnull, "w")
        except OSError:
            pass
        return 0
