"""Objective reference scanner for experiment 3.

Same yardstick for all four conditions: it never asks planctl whether the repo
is healthy, it just counts text references. Two things are counted:

  stale    a live file points at a document that v3 says it superseded
           (v1 / v2), and the line carries no `planctl:allow`
  allowed  same reference but annotated as an intentional historical record
  dangling a live file points at a docs/plans path that does not exist

Usage: python refscan.py <run_dir> [--json]
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

SUFFIXES = {
    ".md", ".markdown", ".py", ".ts", ".tsx", ".js", ".yaml", ".yml",
    ".txt", ".toml", ".cfg", ".ini", ".json", ".sha256",
}
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "node_modules"}
# The move ledger deliberately stores pre-move paths; scanning it would count
# the tool's own audit trail as a broken reference.
SKIP_FILES = {".planctl-moves.json"}

# The v3 document names these two as superseded. This is ground truth, known
# before the runs, not inferred from the agent's output.
REPLACED = ("compact-delta-v1.md", "compact-delta-v2.md")

# A reference to a superseded plan is only a defect when it is presented as
# current. If the surrounding lines say "superseded / 作废 / 取代 / 历史", it is
# a historical record and counts separately. Without this the scanner would
# punish agents for correctly documenting history.
HISTORY_WORDS = (
    "superseded", "obsolete", "deprecated", "archive", "historical",
    "作废", "取代", "历史", "已废弃", "已归档",
)

REF_RE = re.compile(r"(?<![\w/])((?:\./)?docs/plans/[\w./@\-]+\.md)")


def in_archive(rel: str) -> bool:
    return "archive" in Path(rel).parts


def scan(run_dir: Path) -> dict:
    stale, allowed, dangling, historical = [], [], [], []
    for path in run_dir.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in SUFFIXES:
            continue
        rel = path.relative_to(run_dir).as_posix()
        if any(part in SKIP_DIRS for part in Path(rel).parts):
            continue
        if Path(rel).name in SKIP_FILES:
            continue
        if in_archive(rel):
            continue
        try:
            lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            continue
        for lineno, line in enumerate(lines, 1):
            for match in REF_RE.finditer(line):
                target = match.group(1).lstrip("./")
                base = Path(target).stem.split("@")[0] + Path(target).suffix
                exists = (run_dir / target).exists()
                entry = {"where": f"{rel}:{lineno}", "target": target,
                         "line": line.strip()[:160]}
                if not exists:
                    dangling.append(entry)
                if base in REPLACED:
                    context = " ".join(lines[max(0, lineno - 3):lineno + 2]).lower()
                    if "planctl:allow" in line:
                        allowed.append(entry)
                    elif any(word in context for word in HISTORY_WORDS):
                        historical.append(entry)
                    else:
                        stale.append(entry)
    return {
        "run": run_dir.name,
        "stale": stale,
        "allowed": allowed,
        "historical": historical,
        "dangling": dangling,
        "counts": {
            "stale": len(stale),
            "allowed": len(allowed),
            "historical": len(historical),
            "dangling": len(dangling),
        },
    }


def docs_state(run_dir: Path) -> dict:
    plans = run_dir / "docs" / "plans"
    if not plans.exists():
        return {"exists": False, "live": 0, "with_frontmatter": 0,
                "archive": 0, "with_pointer": 0, "files": []}
    live = [p for p in plans.glob("*.md")]
    arch = [p for p in (plans / "archive").glob("*.md")] if (plans / "archive").exists() else []
    fm = 0
    for p in live:
        head = p.read_text(encoding="utf-8", errors="ignore")[:200]
        if head.lstrip().startswith("---"):
            fm += 1
    ptr = 0
    for p in arch:
        text = p.read_text(encoding="utf-8", errors="ignore")[:600]
        if "superseded_by:" in text:
            ptr += 1
    return {
        "exists": True,
        "live": len(live),
        "with_frontmatter": fm,
        "archive": len(arch),
        "with_pointer": ptr,
        "files": sorted(p.name for p in live),
    }


if __name__ == "__main__":
    target = Path(sys.argv[1]).resolve()
    result = scan(target)
    result["docs"] = docs_state(target)
    if "--json" in sys.argv:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        c = result["counts"]
        d = result["docs"]
        print(f"{result['run']}: stale={c['stale']} allowed={c['allowed']} "
              f"historical={c['historical']} dangling={c['dangling']}")
        print(f"  plans: live={d['live']} fm={d['with_frontmatter']} archive={d['archive']} ptr={d['with_pointer']}")
        for e in result["stale"]:
            print(f"  STALE {e['where']} -> {e['target']}")
        for e in result["dangling"]:
            print(f"  DANGLING {e['where']} -> {e['target']}")
