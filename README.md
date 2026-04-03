# Claude Observatory

Session-level analytics and usage intelligence for Claude Code.

See where your tokens go, how your costs trend, and what patterns drive your AI consumption — all from the transcripts Claude Code already writes.

**[Full PRD →](PRD.md)**

## Status

Early development. The core parser and dashboard are functional. Packaging for general use is in progress.

## Quick Look

Observatory parses your Claude Code JSONL transcripts and surfaces:

- **Per-session economics** — tokens, estimated cost, tool calls, cache efficiency
- **Context escalation charts** — watch your context window grow turn by turn
- **Trend analysis** — cost/day, sessions/day, workspace breakdown, month-over-month
- **Activity heatmaps** — when you work, which accounts, which models
- **Terminal statusline** — live token economics in your prompt

## Requirements

- Python 3.9+
- Claude Code (any version that writes JSONL transcripts to `~/.claude/projects/`)
- No external services or API keys needed

## License

MIT
