"""Write a small synthetic projects directory so the tool can be tried with no real data."""

import json
import random
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

PROJECTS = [("web-app", 0.5), ("data-pipeline", 0.3), ("docs-site", 0.2)]
MODELS = [("claude-sonnet-4-6", 0.6), ("claude-opus-4-6", 0.3), ("claude-haiku-4-5", 0.1)]
TOOLS = ["Bash", "Read", "Edit", "Grep", "Write", "Task"]


def _pick(rng, pairs):
    r, acc = rng.random(), 0
    for name, w in pairs:
        acc += w
        if r <= acc:
            return name
    return pairs[-1][0]


def write_demo(root, days=30, seed=7):
    rng = random.Random(seed)
    root = Path(root)
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    for _ in range(days * 2):
        proj = _pick(rng, PROJECTS)
        model = _pick(rng, MODELS)
        start = now - timedelta(days=rng.random() * days, hours=rng.random() * 6)
        turns = int(rng.choice([6, 12, 18, 25, 40, 70, 110]) * (0.8 + rng.random() * 0.4))
        sid = str(uuid.UUID(int=rng.getrandbits(128)))
        d = root / ("-home-demo-" + proj)
        d.mkdir(parents=True, exist_ok=True)
        ctx, t = 12000, start
        with open(d / (sid + ".jsonl"), "w") as fh:
            for i in range(turns):
                t += timedelta(seconds=rng.randint(15, 150))
                grow = rng.randint(600, 3200)
                cached = ctx
                ctx += grow
                usage = {"input_tokens": rng.randint(2, 40), "output_tokens": rng.randint(80, 1500),
                         "cache_read_input_tokens": cached, "cache_creation_input_tokens": grow}
                content = [{"type": "tool_use", "name": rng.choices(TOOLS, [5, 4, 3, 3, 2, 1])[0], "input": {}}] if rng.random() < 0.8 else []
                fh.write(json.dumps({
                    "type": "assistant", "timestamp": t.isoformat().replace("+00:00", "Z"),
                    "cwd": "/home/demo/" + proj, "sessionId": sid, "uuid": str(uuid.uuid4()),
                    "message": {"id": "msg_%s_%d" % (sid[:8], i), "model": model,
                                "usage": usage, "content": content}}) + "\n")
    return root
