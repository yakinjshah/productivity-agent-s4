"""
Developer productivity agent — Scenario 4.

Uses Grep/Glob/Read (via explore helpers), MCP docs, explore subagent, scratchpad,
and plan-vs-direct mode selection.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path

from explore_agent import run_explore_subagent

AGENT_DIR = Path(__file__).resolve().parent
DEFAULT_REPO = AGENT_DIR.parent
SCRATCHPAD = AGENT_DIR / "scratchpad.md"
PROMPTS = AGENT_DIR / "prompts"


class ExecutionMode(str, Enum):
    PLAN = "plan"
    DIRECT = "direct"


@dataclass
class ToolTrace:
    tool: str
    args: str
    result_count: int


def load_scratchpad() -> str:
    if SCRATCHPAD.is_file():
        return SCRATCHPAD.read_text(encoding="utf-8")
    return ""


def append_scratchpad(question: str, findings: str) -> None:
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    block = f"\n## {question}\n_{stamp}_\n\n{findings.strip()}\n"
    existing = load_scratchpad()
    SCRATCHPAD.write_text(existing.rstrip() + block + "\n", encoding="utf-8")


def choose_mode(question: str) -> ExecutionMode:
    """Plan for broad architecture; direct for narrow single-symbol lookups."""
    q = question.lower()
    if any(w in q for w in ("how does", "architecture", "flow", "module", "trace", "explain")):
        return ExecutionMode.PLAN
    if any(w in q for w in ("where is", "find", "line", "file named", "definition of")):
        return ExecutionMode.DIRECT
    return ExecutionMode.PLAN if len(q.split()) > 8 else ExecutionMode.DIRECT


def grep_tool(repo_root: Path, pattern: str) -> list[str]:
    try:
        out = subprocess.run(
            ["rg", "-l", pattern, str(repo_root), "-g", "**/*.{ts,js,py}"],
            capture_output=True,
            text=True,
            timeout=20,
        )
        if out.returncode in (0, 1):
            lines = []
            for line in out.stdout.strip().splitlines()[:15]:
                p = Path(line.strip())
                try:
                    lines.append(str(p.relative_to(repo_root)))
                except ValueError:
                    lines.append(line.strip())
            return lines
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
    hits: list[str] = []
    for p in repo_root.rglob("*.ts"):
        try:
            if re.search(pattern, p.read_text(encoding="utf-8", errors="ignore"), re.I):
                hits.append(str(p.relative_to(repo_root)))
        except OSError:
            continue
        if len(hits) >= 15:
            break
    return hits


def glob_tool(repo_root: Path, pattern: str) -> list[str]:
    needle = pattern.replace("**/", "").replace("*", "").lower()
    out: list[str] = []
    for p in repo_root.rglob("*"):
        if p.is_file() and needle in p.name.lower():
            out.append(str(p.relative_to(repo_root)))
        if len(out) >= 15:
            break
    return out


def read_tool(repo_root: Path, rel_path: str, max_lines: int = 50) -> str:
    path = repo_root / rel_path
    if not path.is_file():
        return f"(missing: {rel_path})"
    lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()[:max_lines]
    return "\n".join(lines)


def fetch_mcp_docs(topic: str) -> str:
    """Optional MCP docs fetch when MCP_DOCS_URL is configured."""
    url = os.environ.get("MCP_DOCS_URL", "").strip()
    if not url:
        return "(MCP docs server not configured — set MCP_DOCS_URL or use .mcp.json)"
    try:
        import urllib.request

        req = urllib.request.Request(url, headers={"User-Agent": "productivity-agent/1.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = resp.read(4000).decode("utf-8", errors="ignore")
        return f"MCP docs snippet for '{topic}':\n{body[:1200]}"
    except Exception as exc:  # noqa: BLE001
        return f"(MCP docs fetch failed: {exc})"


def run_agent(question: str, repo_root: Path, *, dry_run: bool = False) -> dict:
    mode = choose_mode(question)
    trace: list[ToolTrace] = []
    prior = load_scratchpad()

    # Step 1: built-in tools — grep/glob/read (never read all files)
    stop = {"how", "does", "what", "where", "work", "this", "that", "with", "from", "module"}
    keywords = [w for w in re.findall(r"[a-zA-Z]{4,}", question.lower()) if w not in stop]
    pattern = keywords[0] if keywords else "auth"
    grep_hits = grep_tool(repo_root, pattern)
    trace.append(ToolTrace("Grep", pattern, len(grep_hits)))

    glob_hits = glob_tool(repo_root, f"**/*{pattern}*")
    trace.append(ToolTrace("Glob", f"**/*{pattern}*", len(glob_hits)))

    candidates = list(dict.fromkeys(grep_hits + glob_hits))[:5]
    read_outputs: list[str] = []
    for rel in candidates[:3]:
        read_outputs.append(f"--- {rel} ---\n{read_tool(repo_root, rel, 30)}")
    trace.append(ToolTrace("Read", str(candidates[:3]), len(read_outputs)))

    # Step 2: MCP documentation grounding
    mcp_note = fetch_mcp_docs(pattern)

    # Step 3: subagent deep dive (plan mode or complex questions)
    subagent_summary = ""
    if mode == ExecutionMode.PLAN or len(candidates) > 2:
        result = run_explore_subagent(repo_root, question, seed_paths=candidates)
        subagent_summary = result.summary
        trace.append(ToolTrace("Task/explore_subagent", question[:80], len(result.files_read)))

    answer_parts = [
        f"Mode: {mode.value}",
        f"Question: {question}",
        f"Prior scratchpad chars: {len(prior)}",
        f"Grep matches: {len(grep_hits)} | Glob matches: {len(glob_hits)}",
        f"Read files: {', '.join(candidates[:3]) or 'none'}",
        mcp_note,
    ]
    if subagent_summary:
        answer_parts.append(f"Subagent summary:\n{subagent_summary}")
    if read_outputs:
        answer_parts.append("Snippets:\n" + "\n".join(read_outputs[:2]))

    findings = "\n".join(answer_parts)
    if not dry_run:
        append_scratchpad(question, findings)

    return {
        "mode": mode.value,
        "answer": findings,
        "trace": [{"tool": t.tool, "args": t.args, "result_count": t.result_count} for t in trace],
        "scratchpad_path": str(SCRATCHPAD),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Developer productivity agent (Scenario 4)")
    parser.add_argument("question", nargs="?", default="how does the authentication module work?")
    parser.add_argument("--repo", type=Path, default=DEFAULT_REPO, help="Codebase root to explore")
    parser.add_argument("--dry-run", action="store_true", help="Skip scratchpad write")
    parser.add_argument("--json", action="store_true", help="Print JSON trace")
    args = parser.parse_args()

    result = run_agent(args.question, args.repo.resolve(), dry_run=args.dry_run)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(result["answer"])
        print("\n--- trace ---")
        for step in result["trace"]:
            print(f"  {step['tool']}({step['args']}) -> {step['result_count']}")


if __name__ == "__main__":
    main()
