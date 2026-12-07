#!/usr/bin/env python3
"""Render docs/demo.svg from the real output of `claude-observatory --demo`.

Usage: python3 scripts/render_demo_svg.py [out.svg]   (stdlib only)
"""
import math
import os
import subprocess
import sys
from xml.sax.saxutils import escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "docs", "demo.svg")
HEADINGS = {"Claude Observatory", "Cost per day", "By model", "By project",
            "Most expensive sessions", "Long sessions", "Top tools", "Cost is an estimate"}

env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"))
text = subprocess.run([sys.executable, "-m", "claude_observatory", "--demo"],
                      env=env, check=True, capture_output=True, text=True).stdout
lines = text.rstrip("\n").split("\n")

width = math.ceil(max(len(l) for l in lines) * 8.43) + 48
height = 52 + 18 * (len(lines) + 1) - 18 + 20
out = [
    '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" '
    'font-family="Menlo, Consolas, \'DejaVu Sans Mono\', monospace" font-size="14">' % (width, height, width, height),
    '<rect width="100%" height="100%" rx="10" fill="#14171c"/>',
    '<circle cx="22" cy="20" r="6" fill="#ff5f57"/><circle cx="42" cy="20" r="6" fill="#febc2e"/>'
    '<circle cx="62" cy="20" r="6" fill="#28c840"/>',
    '<text x="24" y="52" fill="#7d8590">$ claude-observatory --demo</text>',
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
