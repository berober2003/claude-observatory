"""Read Claude Code JSONL transcripts into per-session summaries.

Everything is read from local files. Nothing is written and nothing is sent
anywhere. Assistant messages are de-duplicated by message id across all files,
because Claude Code writes one line per content block and repeats the same usage
block on each, and because a resumed session can copy earlier history.
"""

import json
import os
from datetime import datetime
from pathlib import Path

from .pricing import turn_cost


def default_projects_dir():
    base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    return Path(base) / "projects"


def _ts(value):
    try:
        t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None
    return t if t.tzinfo else t.astimezone()


def _workspace(slug, cwd):
    if cwd:
        name = os.path.basename(cwd.rstrip("/\\"))
        if name:
            return name
    return slug.strip("-").split("-")[-1] or slug


def _read_turns(path, is_sub):
    """Assistant turns in one file, merged by message id. Returns (turns, cwd, bad_lines)."""
    turns, cwd, bad = {}, None, 0
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except ValueError:
                bad += 1
                continue
            if not isinstance(d, dict):
                continue
            if d.get("cwd") and not cwd and not is_sub:
                cwd = d["cwd"]
            if d.get("type") != "assistant":
                continue
            msg = d.get("message") or {}
            usage = msg.get("usage")
            if not isinstance(usage, dict):
                continue
            key = msg.get("id") or d.get("uuid")
            tools = [b.get("name") for b in (msg.get("content") or [])
                     if isinstance(b, dict) and b.get("type") == "tool_use"]
            prev = turns.get(key)
            if prev:
                tools = prev["tools"] + tools
                if (usage.get("output_tokens") or 0) < (prev["usage"].get("output_tokens") or 0):
                    usage = prev["usage"]
            turns[key] = {"model": msg.get("model"), "usage": usage, "tools": tools,
                          "ts": _ts(d.get("timestamp")) or (prev or {}).get("ts"), "sub": is_sub}
    return turns, cwd, bad


def load_sessions(projects_dir, table, since=None, targets=()):
    """Return (sessions newest first, count of unreadable lines).

    Subagent transcripts (<session>/subagents/*.jsonl) are folded into their
    parent session. A turn that appears in several files belongs to the first
    one read: parent transcripts before subagent ones, then oldest file first.

    targets are model names for the what-if repricing. Each priced turn is
    repriced at the target's rates and the cheaper of the two prices is kept, so
    a turn already on a cheaper model never shows a negative saving. The result
    is s["whatif"][target][actual model] = USD.
    """
    root = Path(projects_dir)
    files = []
    for path in root.glob("*/**/*.jsonl"):
        try:
            mtime = path.stat().st_mtime
        except OSError:
            continue
        if since and mtime < since.timestamp():
            continue  # last written before the window: cannot hold in-window turns
        rel = path.relative_to(root).parts
        files.append((("subagents" in rel), mtime, path, rel))
    files.sort(key=lambda f: (f[0], f[1], str(f[2])))

    sessions, seen, bad_total = {}, set(), 0
    for is_sub, _m, path, rel in files:
        slug = rel[0]
        session_id = rel[1] if len(rel) > 2 else path.stem
        try:
            turns, cwd, bad = _read_turns(path, is_sub)
        except OSError:
            continue
        bad_total += bad
        s = sessions.setdefault(session_id, {
            "session_id": session_id, "slug": slug, "workspace": None,
            "start": None, "end": None, "turns": 0, "models": {},
            "tokens": {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0},
            "cost": 0.0, "unpriced_turns": 0, "tools": {}, "subagent_turns": 0,
            "peak_context": 0, "by_model": {}, "by_day": {},
            "whatif": {t: {} for t in targets},
        })
        if cwd and not s["workspace"]:
            s["workspace"] = _workspace(slug, cwd)
        for key, tr in turns.items():
            if key in seen:
                continue
            seen.add(key)
            u, model, t = tr["usage"], tr["model"], tr["ts"]
            if model == "<synthetic>" or t is None:
                continue
            if s["start"] is None or t < s["start"]:
                s["start"] = t
            if s["end"] is None or t > s["end"]:
                s["end"] = t
            s["turns"] += 1
            if tr["sub"]:
                s["subagent_turns"] += 1
            s["models"][model] = s["models"].get(model, 0) + 1
            s["tokens"]["input"] += u.get("input_tokens") or 0
            s["tokens"]["output"] += u.get("output_tokens") or 0
            s["tokens"]["cache_read"] += u.get("cache_read_input_tokens") or 0
            s["tokens"]["cache_write"] += u.get("cache_creation_input_tokens") or 0
            ctx = ((u.get("input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0)
                   + (u.get("cache_creation_input_tokens") or 0))
            if not tr["sub"]:
                s["peak_context"] = max(s["peak_context"], ctx)
            c = turn_cost(model, u, table)
            bm = s["by_model"].setdefault(model, [0, 0.0])
            bm[0] += 1
            if c is None:
                s["unpriced_turns"] += 1
            else:
                s["cost"] += c
                bm[1] += c
                for target in targets:
                    tc = turn_cost(target, u, table)
                    wm = s["whatif"][target]
                    wm[model] = wm.get(model, 0.0) + (c if tc is None else min(c, tc))
                day = t.astimezone().date().isoformat()
                s["by_day"][day] = s["by_day"].get(day, 0.0) + c
            for name in tr["tools"]:
                s["tools"][name] = s["tools"].get(name, 0) + 1
    out = []
    for s in sessions.values():
        if not s["turns"] or s["start"] is None:
            continue
        if since and s["end"] < since:
            continue
        s["workspace"] = s["workspace"] or _workspace(s["slug"], None)
        s["model"] = max(s["models"], key=s["models"].get) if s["models"] else None
        out.append(s)
    out.sort(key=lambda x: x["start"], reverse=True)
    return out, bad_total
