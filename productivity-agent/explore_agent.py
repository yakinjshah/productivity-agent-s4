"""Explore subagent — deep-dive helper invoked by productivity-agent/agent.py."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ExploreResult:
    topic: str
    summary: str
    entry_points: list[str]
    files_read: list[str]


def _grep(repo_root: Path, pattern: str, glob: str = "**/*") -> list[str]:
    try:
        out = subprocess.run(
            ["rg", "-l", pattern, str(repo_root), "-g", glob],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if out.returncode in (0, 1):
            return [line.strip() for line in out.stdout.splitlines() if line.strip()][:20]
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
    # Fallback: simple walk
    hits: list[str] = []
    for p in repo_root.rglob("*"):
        if not p.is_file() or p.suffix not in {".ts", ".js", ".py", ".md"}:
            continue
        try:
            if re.search(pattern, p.read_text(encoding="utf-8", errors="ignore"), re.I):
                hits.append(str(p.relative_to(repo_root)))
        except OSError:
            continue
        if len(hits) >= 20:
            break
    return hits


def _glob(repo_root: Path, pattern: str) -> list[str]:
    # pattern like **/*auth*
    needle = pattern.replace("**/", "").replace("*", "")
    out: list[str] = []
    for p in repo_root.rglob("*"):
        if p.is_file() and needle.lower() in p.name.lower():
            out.append(str(p.relative_to(repo_root)))
        if len(out) >= 20:
            break
    return out


def _read_snippet(repo_root: Path, rel: str, max_lines: int = 40) -> str:
    path = repo_root / rel
    if not path.is_file():
        return ""
    lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()[:max_lines]
    return "\n".join(lines)


def run_explore_subagent(
    repo_root: Path,
    topic: str,
    seed_paths: list[str] | None = None,
) -> ExploreResult:
    """Simulated explore subagent: grep/glob/read then return concise summary."""
    keywords = re.findall(r"[a-zA-Z]{4,}", topic.lower())
    keyword = keywords[0] if keywords else "auth"

    matched = list(dict.fromkeys(_grep(repo_root, keyword) + _glob(repo_root, f"**/*{keyword}*")))
    if seed_paths:
        matched = list(dict.fromkeys(seed_paths + matched))[:15]

    files_read = matched[:5]
    snippets: list[str] = []
    entry_points: list[str] = []
    for rel in files_read:
        snippet = _read_snippet(repo_root, rel)
        if snippet:
            snippets.append(f"--- {rel} ---\n{snippet[:800]}")
            for i, line in enumerate(snippet.splitlines(), 1):
                if re.search(r"(export|class|function|@Module|Guard|Middleware)", line):
                    entry_points.append(f"{rel}:{i}")
                    break

    chain = " -> ".join(files_read[:4]) if files_read else "(no matches)"
    summary = (
        f"Deep dive on '{topic}':\n"
        f"- Entry points: {', '.join(entry_points[:5]) or 'none found'}\n"
        f"- Call chain (approx): {chain}\n"
        f"- Files inspected: {len(files_read)}\n"
        f"- Use parent agent for follow-up edits; subagent returns summary only."
    )

    return ExploreResult(
        topic=topic,
        summary=summary,
        entry_points=entry_points[:10],
        files_read=files_read,
    )
