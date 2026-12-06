# Claude Observatory

Session-level analytics and usage intelligence for Claude Code. It reads the transcripts Claude Code already writes to your machine and shows you what your sessions cost and where the tokens went.

![Claude Observatory report on synthetic demo data](docs/demo.svg)

That screenshot is synthetic data from `--demo`. Yours will have your own numbers.

## Install

```bash
uv tool install git+https://github.com/berober2003/claude-observatory.git
```

No uv? `pipx install git+https://github.com/berober2003/claude-observatory.git` does the same thing. It needs Python 3.9 or newer and has no other dependencies.

## Quickstart

```bash
claude-observatory              # last 30 days of your own sessions
claude-observatory --days 7     # shorter window, much faster
claude-observatory --demo       # try it on made-up data first
```

It finds your transcripts in `~/.claude/projects` (or `$CLAUDE_CONFIG_DIR/projects`). On a big history the first run takes a while, because it reads every transcript in the window. About 3,400 sessions took 26 seconds on my laptop, and a 7-day window is a lot quicker.

Other flags:

- `--redact` swaps project names for `project-1`, `project-2`... so you can paste a report somewhere without leaking client names.
- `--json` prints one JSON object per session, for your own scripts.
- `--pricing prices.json` overrides the built-in price table.
- `--projects-dir PATH` points at a different transcript folder.

## What it measures

- Sessions, turns, and tokens split into input, output, cache read and cache write
- Cache hit rate across everything in the window
- Estimated cost per day, per model and per project
- The five most expensive sessions, with their peak context size
- How much of your spend comes from sessions that ran 60+ turns
- Your most-used tools

Every turn in a transcript carries an exact `usage` block, so the token counts are real. The dollar figure is a calculation: tokens times Anthropic's list prices. If you're on Pro, Max or Team you pay a flat fee, so read the number as "how much did this session eat compared with that one", not as a bill. Prices change. The table is in `src/claude_observatory/pricing.py`, and a model that isn't in it is counted as unpriced and left out of the cost, never guessed at. Fast-mode surcharges aren't modelled.

Claude Code writes one line per content block and repeats the same usage on each, so the parser de-duplicates by message id. Subagent transcripts are folded into the session that launched them, and a turn copied into a resumed session is counted once. A session counts if it was active in your window, so its earlier days are included.

## Privacy

Everything runs on your machine. The code imports no networking libraries, reads transcript files, prints to your terminal and writes nothing to disk. (`--demo` generates its fake data in a temp folder and deletes it.) No telemetry, no account, no API key. Check it yourself: it's a handful of small files in `src/claude_observatory/`.

## What's here and what isn't

This is v0.1: the parser, the cost math and the terminal report. [PRD.md](PRD.md) is the design doc for where it's going (SQLite storage, a SessionEnd hook, a statusline, a web dashboard). None of that ships yet.

## License

MIT. Built by [Ben Roberts](https://benroberts.ai).
