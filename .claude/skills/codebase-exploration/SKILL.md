---
name: codebase-exploration
description: Explore large codebases incrementally with Grep/Glob/Read, subagent deep dives, and scratchpad persistence.
allowed-tools: Grep Glob Read Task Write Edit
---

# Codebase exploration skill

Use this skill when an engineer asks how a feature works in an unfamiliar repo.

## Workflow

1. **Search first** — Grep for keywords, Glob for file patterns. Never Read every file.
2. **Read selectively** — open only matched files (max 5 per question).
3. **Delegate deep dives** — spawn explore subagent via Task for multi-file tracing.
4. **Persist findings** — append to `productivity-agent/scratchpad.md`.
5. **Mode selection** — plan mode for architecture/flow questions; direct mode for single-symbol lookups.

## Subagent handoff

Load prompt from `productivity-agent/prompts/explore_subagent.txt`.
Pass TOPIC and SEED_PATHS. Expect structured summary only (no raw dumps).

## MCP

`.mcp.json` connects NestJS docs fetch server and filesystem server for grounded answers.

## Run locally

```bash
cd productivity-agent
python agent.py "how does the authentication module work?"
python agent.py "where is JwtAuthGuard defined?" --json
```

Student ID: 2026-2400
