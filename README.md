# Claude Observatory

Session-level analytics and usage intelligence for Claude Code. It reads the transcripts Claude Code already writes to your machine and shows you what your sessions cost and where the tokens went.

![Claude Observatory report on synthetic demo data](docs/demo.svg)

That screenshot is synthetic data from `--demo --what-if claude-sonnet-5-5`, trimmed to the summary and the what-if section. Yours will have your own numbers.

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

It finds your transcripts in `~/.claude/projects` (or `$CLAUDE_CONFIG_DIR/projects`). On a big history the first run takes a while, because it reads every transcript in the window, so a shorter window is quicker.

Other flags:

- `--redact` swaps project names for `project-1`, `project-2`... so you can paste a report somewhere without leaking client names.
- `--json` prints one JSON object per session, for your own scripts, then a last `{"report": ...}` line with the summary sentences and any what-if results.
- `--what-if MODEL` reprices your sessions at another model's rates. Repeat it to compare several. See below.
- `--no-summary` hides the "Where the money went" section.
- `--pricing prices.json` overrides the built-in price table.
- `--projects-dir PATH` points at a different transcript folder.

## What it measures

Costs are API list prices. On a Pro or Max plan that is not what you paid; it shows what your usage is worth and where it went.

- Sessions, turns, and tokens split into input, output, cache read and cache write
- Cache hit rate across everything in the window
- A short plain-English summary of where the money went
- Estimated cost per day, per model and per project
- The five most expensive sessions, with their peak context size
- How much of your spend comes from sessions that ran 60+ turns
- Your most-used tools

Every turn in a transcript carries an exact `usage` block, so the token counts are real. The dollar figure is a calculation: tokens times Anthropic's list prices. If you're on Pro, Max or Team you pay a flat fee, so read the number as "how much did this session eat compared with that one", not as a bill. Prices change. The table is in `src/claude_observatory/pricing.py`, and a model that isn't in it is counted as unpriced and left out of the cost, never guessed at. Fast-mode surcharges aren't modelled.

Claude Code writes one line per content block and repeats the same usage on each, so the parser de-duplicates by message id. Subagent transcripts are folded into the session that launched them, and a turn copied into a resumed session is counted once. A session counts if it was active in your window, so its earlier days are included.

## What if I'd used a cheaper model?

Add `--what-if MODEL` and every session is repriced at that model's rates, using the same token counts. You get the total next to what it would have been, and the ten sessions where switching would have saved the most. A turn that already ran on a model at or below that price keeps its price, so nothing shows a negative saving.

```bash
claude-observatory --what-if claude-sonnet-5-5
claude-observatory --what-if claude-sonnet-5-5 --what-if claude-haiku-5-5
```

Sample from `--demo --what-if claude-sonnet-5-5` (the savings table is cut to five rows here):

```
What if you had used claude-sonnet-5-5?
  Actual $64.68   At claude-sonnet-5-5 $48.14   Saved $16.54 (26%)

Top sessions by savings
  session            project     actual model  turns  actual  what-if  saved
  12-05 15:39        web-app  claude-opus-5-5    106   $5.06    $2.53  $2.53
  11-07 01:45        web-app  claude-opus-5-5     98   $4.66    $2.33  $2.33
  11-12 08:56        web-app  claude-opus-5-5     97   $4.62    $2.31  $2.31
  11-08 10:10  data-pipeline  claude-opus-5-5     98   $4.31    $2.16  $2.16
  11-17 12:52        web-app  claude-opus-5-5     78   $3.41    $1.70  $1.70
  Estimate: same tokens at the other model's price. A cheaper model may take more turns or fail on hard work.
```

The default report also opens with a few plain sentences on where the money went. Its last sentence uses the same idea: Opus, Fable and Mythos work repriced at Sonnet, Sonnet work repriced at Haiku.

It is an estimate. A cheaper model may need more turns or fail on hard work, and nothing here measures that. Models with no price in the table stay out of both sides.

If you want live monitoring or multi-agent support, [ccusage](https://github.com/ccusage/ccusage) and [agentsview](https://github.com/kenn-io/agentsview) do more. This answers one question they don't.

## Privacy

Everything runs on your machine. The code imports no networking libraries, reads transcript files, prints to your terminal and writes nothing to disk. (`--demo` generates its fake data in a temp folder and deletes it.) No telemetry, no account, no API key. Check it yourself: it's a handful of small files in `src/claude_observatory/`.

## What's here and what isn't

This is v0.1: the parser, the cost math and the terminal report. [PRD.md](PRD.md) is the design doc for where it's going (SQLite storage, a SessionEnd hook, a statusline, a web dashboard). None of that ships yet.

## License

MIT. Built by [Ben Roberts](https://benroberts.ai).
