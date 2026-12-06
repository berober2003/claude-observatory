> **Design doc.** This describes where the project is headed. What ships today is the terminal report in the README; the database, hook, statusline and dashboard below are planned, not built.

# Claude Observatory — Product Requirements Document

## The Problem

Claude Code users have no visibility into how they consume AI compute. They hit rate limits, blow through subscription allowances, and have no idea why. The tools that exist (Anthropic's usage dashboard, `/context` command) show current-session snapshots — not longitudinal patterns.

Nate Jones quantified this in his April 2026 piece: users routinely burn 5-10x the tokens they need on the same work. The patterns are consistent and fixable — conversation sprawl, raw document ingestion, model misuse, plugin bloat — but nobody can see them because the data isn't surfaced.

The models aren't expensive. The habits are expensive. And you can't fix habits you can't see.

## What Claude Observatory Does

Claude Observatory is a local-first analytics tool that parses your Claude Code session transcripts and surfaces the economics of how you use AI. It answers:

- **How much am I spending per session?** Per-session cost estimates based on model pricing and actual token consumption.
- **Where are my tokens going?** Per-turn escalation curves showing how context grows over a conversation. Tool call breakdowns showing which operations cost the most.
- **Am I getting better or worse?** Trend lines over days, weeks, months. Period-over-period comparisons. Workspace and account breakdowns.
- **When do I work, and how?** Activity heatmaps by day and hour. Model usage patterns. Session duration distributions.

## Design Principles

1. **Local-first.** Your transcript data never leaves your machine unless you choose to export it. The parser runs locally. The database is local SQLite. No cloud dependency required.

2. **Zero-config capture.** Claude Code already writes JSONL transcripts to `~/.claude/projects/`. Observatory reads those files. No OTel setup, no API keys, no infrastructure. If you use Claude Code, you already have the data.

3. **Transcript is truth.** Every assistant message in the transcript includes a `usage` block with exact token counts — input, output, cache reads, cache writes. Observatory computes costs from these, not from estimates or sampling.

4. **Show the economics, not just the numbers.** Raw token counts are meaningless to most users. Observatory translates tokens into dollars, trends, and actionable patterns. "You spent $47 this week, up 30% from last week, mostly because Thursday's session ran 85 turns without a fresh start."

5. **Works for teams.** Support multiple Claude accounts (personal, team/enterprise) with automatic detection. Workspace-aware so shared-machine or multi-project users can filter and compare.

## Architecture

```
~/.claude/projects/           Claude Code writes transcripts here (already exists)
    ├── {workspace}/{session}.jsonl
    └── {workspace}/{session}/subagents/*.jsonl

claude-observatory/
    ├── parser.py              Reads JSONL → session summary dict
    ├── backfill.py            One-time parse of all historical sessions
    ├── store.py               SQLite storage layer
    ├── export.py              Export to JSON for static dashboard
    ├── hook.py                SessionEnd hook for real-time capture
    ├── statusline.sh          Terminal statusline showing live token economics
    └── dashboard/             Static web dashboard (Astro/React or plain HTML)
        ├── index.html         Summary: today/wtd/mtd stats, trend chart, workspace breakdown
        └── observatory.html   Deep-dive: session list, detail, trends, activity
```

### Data Flow

**Real-time (per session):**
```
Session ends → SessionEnd hook → parser.py → SQLite → export.py → dashboard refreshes
```

**Backfill (one-time):**
```
backfill.py scans ~/.claude/projects/ → parser.py per file → SQLite
```

**Statusline (live during session):**
```
Claude Code pipes session JSON to statusline.sh on every assistant message
→ Shows context fill, cache ratio, rate limit burn, session health indicator
```

## Data Model

### What the Transcript Contains

Each assistant message in a Claude Code JSONL transcript includes:

```json
{
  "type": "assistant",
  "timestamp": "2026-04-02T22:36:31.219Z",
  "message": {
    "model": "claude-opus-4-6",
    "usage": {
      "input_tokens": 32850,
      "output_tokens": 1040,
      "cache_creation_input_tokens": 5000,
      "cache_read_input_tokens": 27000,
      "service_tier": "standard"
    },
    "content": [
      { "type": "text", "text": "..." },
      { "type": "tool_use", "name": "Bash", "input": { "command": "..." } }
    ]
  }
}
```

This gives us per-turn: exact token counts (input, output, cache read, cache write), model used, tools called, and timestamp. That's everything needed to compute session economics.

### Session Summary Schema

The parser produces one summary per session:

```json
{
  "session_id": "fc2b98ca-...",
  "timestamp_start": "2026-04-02T16:36:31Z",
  "timestamp_end": "2026-04-02T17:18:45Z",
  "duration_minutes": 42.2,
  "workspace": "my-project",
  "account": "Team Premium",
  "model": "claude-opus-4-6",
  "turns": 43,
  "tokens_input": 1796296,
  "tokens_output": 6670,
  "tokens_cache_read": 1493343,
  "tokens_cache_write": 302953,
  "cost_usd": 35.36,
  "tools": { "Bash": 18, "Read": 5, "Edit": 1 },
  "subagent_count": 3,
  "turn_details": [
    {
      "turn": 1,
      "input_tokens": 32850,
      "output_tokens": 30,
      "cache_read": 0,
      "cache_write": 32848,
      "tools": ["Bash"]
    }
  ]
}
```

### Cost Computation

Estimated cost per session, computed from token counts and published model pricing:

Prices live in `src/claude_observatory/pricing.py` (list prices, per million tokens) and can be overridden with `--pricing`.

**Important:** These are estimated costs based on API pricing. Subscription users (Pro, Max, Team) don't pay per-token — they pay a flat monthly fee. The estimates are still useful for understanding relative consumption and identifying waste, but they don't represent actual charges.

### Workspace Detection

Derived from the transcript file path. Claude Code stores transcripts under `~/.claude/projects/{workspace-slug}/`. The slug encodes the project directory, so the parser maps slugs to human-readable workspace names via a configurable mapping.

### Account Detection

On macOS, the active Claude account is stored in the system keychain under `Claude Code-credentials`. The `subscriptionType` field distinguishes account types (e.g., `team` vs `individual`). Users configure a mapping from subscription type to account label.

On other platforms, account can be set manually in config or inferred from workspace.

## Terminal Statusline

A shell script that receives session state JSON from Claude Code on every assistant message and renders a multi-line status bar:

```
Opus 4.6 [1M]  ⚡ ctx 3% (32k/1M)  2m  $0.04
in:8.5k  out:1.2k  cache-r:2.0k  cache-w:5.0k  ⟲ 28% hit
5hr ░░░░░░░░░░ 8%  ↻4h0m   7day █░░░░░░░░░ 12%  ↻6d0h
```

**Line 1:** Model, context fill (color-coded green→yellow→orange→red), session duration, estimated cost
**Line 2:** Token breakdown with cache hit ratio (higher = better = getting the 90% cache discount)
**Line 3:** Rate limit bars with time until reset (Pro/Max subscribers only)

**Conversation health indicators:**
- `⚡` Fresh (under 15% context used)
- `✦` Working (15-40%)
- `⚠` Getting heavy — consider starting a new conversation (40-65%)
- `🔥` Start a new conversation (65-85%)
- `💀` Full price on everything (85%+)

Configured in `~/.claude/settings.json`:
```json
{
  "statusLine": {
    "type": "command",
    "command": "bash ~/.claude-observatory/statusline.sh"
  }
}
```

## Web Dashboard

### Summary Page (`/`)

Three stat cards showing Today, Week to Date, and Month to Date:
- Sessions count
- Total tokens consumed
- Estimated cost
- Model mix (e.g., "38 Opus / 4 Sonnet")

30-day cost trend line chart with prior month overlay for month-over-month comparison.

Workspace breakdown with horizontal bars showing relative cost distribution.

Link to the Observatory deep-dive.

### Observatory Page (`/observatory`)

**Sessions Tab (default):**
- Filterable session list with time period, workspace, and account dropdowns
- Sortable columns: date, workspace, model, turns, tokens, cost, duration
- Click into any session for detail view:
  - Context escalation chart (input tokens per turn — shows the "staircase" of growing context)
  - Tool usage horizontal bar chart
  - Session metadata (duration, account, model, subagent count)

**Trends Tab:**
- Estimated cost per day (line/bar chart, 30/60/90d range)
- Sessions per day
- Workspace cost breakdown over time (weekly table)

**Activity Tab:**
- Time period selector (30d / 60d / 90d / All Time)
- Account split cards showing session count, percentage, and cost per account
- Usage hours heatmap: 7x24 grid (day of week x hour of day), color intensity = session volume
- Model mix over time (weekly table)

## Installation

### Quick Start (Backfill + Dashboard)

```bash
git clone https://github.com/berober2003/claude-observatory.git
cd claude-observatory
python3 backfill.py              # Parse all existing sessions
python3 -m http.server 8080 -d dashboard/   # View dashboard
```

### Real-Time Capture

Add to `~/.claude/settings.json`:
```json
{
  "hooks": {
    "SessionEnd": [{
      "hooks": [{
        "type": "command",
        "command": "python3 ~/.claude-observatory/hook.py",
        "timeout": 30
      }]
    }]
  }
}
```

### Statusline

Add to `~/.claude/settings.json`:
```json
{
  "statusLine": {
    "type": "command",
    "command": "bash ~/.claude-observatory/statusline.sh"
  }
}
```

## Configuration

```yaml
# ~/.claude-observatory/config.yaml

# Workspace name mapping (slug from path → display name)
workspaces:
  "my-project": "My Project"
  "work-repo": "Work"

# Account mapping (subscription type → label)
accounts:
  team: "Work Account"
  individual: "Personal"

# Model pricing (override defaults if needed)
pricing:
  claude-opus-4-6:
    input: 15.00
    output: 75.00
    cache_read: 1.50
    cache_write: 18.75

# Dashboard
dashboard:
  port: 8080
  export_path: "./dashboard/data"
```

## Requirements

- Python 3.9+
- Claude Code (any version that writes JSONL transcripts)
- macOS, Linux, or WSL (for keychain-based account detection: macOS only; other platforms use config)
- No external services, no API keys, no accounts needed

## What This Is Not

- **Not a replacement for Anthropic's usage dashboard.** Anthropic tracks actual billing. Observatory tracks local session economics. They're complementary.
- **Not a monitoring service.** This runs locally, on your data, for your eyes. It doesn't phone home, aggregate across users, or require an account.
- **Not an optimization tool (yet).** Phase 1 is visibility. Showing you the patterns. Future phases could add automated suggestions ("you ran 60 turns — consider a fresh start"), session scoring, and waste detection.

## Phases

### Phase 1: Core Pipeline (MVP)
- Transcript parser
- Local SQLite storage
- Backfill script for historical sessions
- SessionEnd hook for real-time capture
- Terminal statusline
- Static web dashboard (summary + observatory pages)

### Phase 2: Intelligence Layer
- Session "report card" scoring (clean vs. sloppy, based on conversation length, cache efficiency, model routing)
- Automated suggestions (when to start fresh, when to switch models)
- Cost anomaly detection (flag sessions that cost 3x+ the average)
- Plugin/skill boot tax tracking (how much context is consumed before you type)

### Phase 3: Team Features
- Shared dashboard for team accounts
- Aggregate team analytics (who's burning what, on which projects)
- Budget tracking against subscription tiers
- Export to CSV/JSON for further analysis

## Prior Art

- Anthropic Admin API — provides organization-level usage data, but no session-level detail
- Claude Code `/context` command — shows current session snapshot, no history
- OTel integration — Claude Code can emit metrics via OpenTelemetry, but requires collector infrastructure
- Community: Grafana + VictoriaMetrics + OTel setups exist but require significant infrastructure
- Nate Jones's "Stupid Button" — diagnostic prompt, not a persistent tool

Observatory fills the gap between "I can see my current session" and "I understand my usage patterns over time" without requiring any infrastructure beyond what Claude Code already provides.
