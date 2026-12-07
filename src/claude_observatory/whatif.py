"""What-if repricing and the plain-English summary.

Both work on the session summaries from parser.load_sessions. Nothing here reads
files or prices anything itself: the parser reprices each turn, this module adds
the results up and words them.
"""

from .pricing import price_for

CAVEAT = ("Estimate: same tokens at the other model's price. "
          "A cheaper model may take more turns or fail on hard work.")

# Cheapest current model in each family, used for the default "step down" line.
SONNET = "claude-sonnet-5-5"
HAIKU = "claude-haiku-5-5"


def step_down(model):
    """The cheaper model a given model would move to, or None."""
    name = (model or "").lower()
    if any(f in name for f in ("opus", "fable", "mythos")):
        return SONNET
    if "sonnet" in name:
        return HAIKU
    return None


def session_what_if(s, target):
    return sum(s["whatif"].get(target, {}).values())


def what_if_result(sessions, target, ws, limit=10):
    actual = sum(s["cost"] for s in sessions)
    alt = sum(session_what_if(s, target) for s in sessions)
    rows = []
    for s in sessions:
        w = session_what_if(s, target)
        saved = max(s["cost"] - w, 0.0)
        rows.append({"session_id": s["session_id"], "started": s["start"].isoformat(),
                     "project": ws(s["workspace"]), "model": s["model"], "turns": s["turns"],
                     "actual_cost": s["cost"], "what_if_cost": w, "saved": saved})
    rows = [r for r in rows if r["saved"] > 0]
    rows.sort(key=lambda r: -r["saved"])
    return {"model": target, "actual_cost": actual, "what_if_cost": alt,
            "saved": max(actual - alt, 0.0), "top_sessions": rows[:limit]}


def _plural(n, word):
    return "%s %s%s" % (format(n, ","), word, "" if n == 1 else "s")


def summary_lines(sessions, money):
    """Three or four plain sentences about where the money went. [] if nothing is priced."""
    total = sum(s["cost"] for s in sessions)
    if total <= 0:
        return []
    first = min(s["start"] for s in sessions).astimezone().date()
    last = max(s["start"] for s in sessions).astimezone().date()
    days = (last - first).days + 1
    out = ["At API prices, your usage comes to %s over %s across %s." % (money(total), _plural(days, "day"), _plural(len(sessions), "session"))]
    if len(sessions) > 5:
        top5 = sum(sorted((s["cost"] for s in sessions), reverse=True)[:5])
        out.append("The 5 most expensive sessions were %.0f%% of it." % (top5 / total * 100))
    by_model = {}
    for s in sessions:
        for m, (_n, c) in s["by_model"].items():
            by_model[m] = by_model.get(m, 0.0) + c
    top_model, top_cost = max(by_model.items(), key=lambda kv: kv[1])
    out.append("%.0f%% of it was on %s." % (top_cost / total * 100, top_model))
    target = step_down(top_model)
    if target:
        alt = sum(s["whatif"].get(target, {}).get(top_model, 0.0) for s in sessions)
        if top_cost - alt >= 0.005:
            out.append("Running the %s work on %s instead would have cost about %s in total, not %s."
                       % (top_model, target, money(total - top_cost + alt), money(total)))
    return out
