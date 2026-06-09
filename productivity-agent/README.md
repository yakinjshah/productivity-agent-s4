# Productivity agent (Scenario 4)

Developer productivity agent layered on top of the NestJS exemplar fork.

## Student work

| Path | Purpose |
|------|---------|
| `agent.py` | Main loop — Grep/Glob/Read, plan vs direct, scratchpad, subagent dispatch |
| `explore_agent.py` | Explore subagent deep-dive helper |
| `scratchpad.md` | Persistent findings between runs |
| `prompts/` | System, explore, and subagent prompts |
| `.mcp.json` | MCP docs + filesystem servers |
| `.claude/skills/codebase-exploration/` | Reusable Claude Code skill |

## Quick start

```bash
cd productivity-agent
python agent.py "how does the authentication module work?"
```

## Plan vs direct

- **Plan** — broad questions (`how does X work`, architecture, flows)
- **Direct** — narrow lookups (`where is`, `find definition`)

Student ID: **2026-2400** (BusinessLabs assessment)
