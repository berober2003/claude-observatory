#!/usr/bin/env python3
"""Render docs/demo.svg from the real output of `claude-observatory --demo`.

Usage: python3 scripts/render_demo_svg.py [out.svg] [--keep PREFIX,PREFIX...] [tool flags...]   (stdlib only)
Tool flags default to --demo. --keep shows only the report blocks that start with one of
the prefixes (blocks are separated by blank lines), to keep the image short.
"""
import math
import os
import subprocess
import sys
from xml.sax.saxutils import escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
args = sys.argv[1:]
OUT = args.pop(0) if args and args[0].endswith(".svg") else os.path.join(ROOT, "docs", "demo.svg")
KEEP = None
if "--keep" in args:
    i = args.index("--keep")
    KEEP = tuple(args[i + 1].split(","))
    del args[i:i + 2]
FLAGS = args or ["--demo"]
HEADINGS = {"Claude Observatory", "Cost per day", "By model", "By project",
            "Most expensive sessions", "Long sessions", "Top tools", "Cost is an estimate",
            "Where the money went", "What if you had used", "Top sessions by savings"}

env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"))
text = subprocess.run([sys.executable, "-m", "claude_observatory"] + FLAGS,
                      env=env, check=True, capture_output=True, text=True).stdout
lines = text.rstrip("\n").split("\n")
if KEEP:
    blocks, cur = [], []
    for l in lines + [""]:
        if l:
            cur.append(l)
        elif cur:
            blocks.append(cur)
            cur = []
    lines = []
    for b in blocks:
        if b[0].startswith(KEEP):
            lines += b + [""]
    lines = lines[:-1]

width = math.ceil(max(len(l) for l in lines) * 8.43) + 48
height = 52 + 18 * (len(lines) + 1) - 18 + 20
out = [
    '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" '
    'font-family="Menlo, Consolas, \'DejaVu Sans Mono\', monospace" font-size="14">' % (width, height, width, height),
    '<rect width="100%" height="100%" rx="10" fill="#14171c"/>',
    '<circle cx="22" cy="20" r="6" fill="#ff5f57"/><circle cx="42" cy="20" r="6" fill="#febc2e"/>'
    '<circle cx="62" cy="20" r="6" fill="#28c840"/>',
    '<text x="24" y="52" fill="#7d8590">$ claude-observatory %s</text>' % escape(" ".join(FLAGS)),
]
y = 76
for l in lines:
    color = "#79c0ff" if l.startswith(tuple(HEADINGS)) else "#e6edf3"
    out.append('<text x="24" y="%d" fill="%s" xml:space="preserve">%s</text>' % (y, color, escape(l)))
    y += 18
out.append("</svg>")
with open(OUT, "w") as fh:
    fh.write("\n".join(out))
print("wrote", OUT, width, "x", height)
