#!/usr/bin/env python3
"""planctl - lifecycle control for agent-written plan documents.

Two levels:
  docs/plans/<topic>.md          topic doc, always exactly one active per topic
  docs/plans/tasks/<task>.md     task plan, one-shot, must be closed out
  docs/plans/archive/<name>.md   superseded / closed documents, read-only

The checker only enforces mechanical invariants (uniqueness, supersede links,
reference validity, staleness signals). It never judges prose semantics.
"""

from __future__ import annotations

import argparse
import ast
import datetime as dt
import difflib
import os
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

PLANS = "docs/plans"
TASKS = f"{PLANS}/tasks"
ARCHIVE = f"{PLANS}/archive"

KINDS = {"topic", "task"}
STATUSES = {"active", "superseded", "closed", "abandoned", "draft"}
SCAN_SUFFIXES = {".md", ".py", ".ts", ".tsx", ".js", ".jsx", ".yaml", ".yml", ".toml", ".rst", ".txt", ".sha256"}
# Per-line opt-out for references that must stay historical (audit records,
# changelogs, quoted past states). Keep it rare: every use is greppable.
ALLOW_MARK = "planctl:allow"
SKIP_DIRS = {".git", ".venv", "node_modules", "__pycache__", ".pytest_cache", ".planctl-hook", "dist", "build"}

ERR = "error"
WARN = "warning"

@dataclass
class Doc:
    path: Path
    rel: str
    meta: dict[str, object]
    text: str
    body: str
    is_archive: bool = False

    @property
    def kind(self) -> str:
        return str(self.meta.get("kind", ""))

    @property
    def topic(self) -> str:
        return str(self.meta.get("topic", ""))

    @property
    def status(self) -> str:
        return str(self.meta.get("status", ""))

    @property
    def version(self) -> int:
        try:
            return int(self.meta.get("version", 0))
        except (TypeError, ValueError):
            return 0

    @property
    def updated(self) -> str:
        return str(self.meta.get("updated", ""))

    @property
    def targets(self) -> list[str]:
        return as_list(self.meta.get("targets"))

    @property
    def superseded_by(self) -> str:
        return str(self.meta.get("superseded_by", ""))

@dataclass
class Finding:
    level: str
    code: str
    where: str
    message: str
    # Only set when one root governs several projects: the project this finding
    # belongs to, relative to the root. Empty means "the root itself".
    project: str = ""

    def as_dict(self) -> dict[str, str]:
        return {
            "level": self.level, "code": self.code, "where": self.where,
            "message": self.message, "project": self.project,
        }

@dataclass
class Report:
    findings: list[Finding] = field(default_factory=list)

    def add(self, level: str, code: str, where: str, message: str) -> None:
        self.findings.append(Finding(level, code, where, message))

    @property
    def errors(self) -> list[Finding]:
        return [f for f in self.findings if f.level == ERR]

    @property
    def warnings(self) -> list[Finding]:
        return [f for f in self.findings if f.level == WARN]

# --------------------------------------------------------------------------- io

def as_list(value: object) -> list[str]:
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return [str(v) for v in value]
    return [str(value)]

def parse_scalar(raw: str) -> object:
    raw = raw.strip()
    if raw.startswith("[") and raw.endswith("]"):
        inner = raw[1:-1].strip()
        if not inner:
            return []
        return [part.strip().strip("'\"") for part in inner.split(",") if part.strip()]
    if (raw.startswith('"') and raw.endswith('"')) or (raw.startswith("'") and raw.endswith("'")):
        return raw[1:-1]
    return raw

def read_doc(path: Path, root: Path) -> Doc:
    text = path.read_text(encoding="utf-8")
    try:
        rel = path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        rel = path.as_posix()
    meta: dict[str, object] = {}
    body = text
    match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if match:
        body = text[match.end():]
        for line in match.group(1).splitlines():
            if not line.strip() or line.lstrip().startswith("#") or ":" not in line:
                continue
            key, value = line.split(":", 1)
            meta[key.strip()] = parse_scalar(value)
    return Doc(path=path, rel=rel, meta=meta, text=text, body=body, is_archive=rel.startswith(ARCHIVE + "/"))

def iter_docs(root: Path) -> list[Doc]:
    base = root / PLANS
    if not base.is_dir():
        return []
    docs = []
    for path in sorted(base.rglob("*.md")):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.name.lower() == "readme.md":
            continue
        docs.append(read_doc(path, root))
    return docs

def write_meta(doc: Doc, updates: dict[str, str]) -> None:
    """Rewrite frontmatter keys in place, keeping key order and everything else."""
    lines = doc.text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        raise SystemExit(f"{doc.rel}: missing frontmatter")
    end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    block = lines[1:end]
    seen = set()
    for i, line in enumerate(block):
        if ":" not in line:
            continue
        key = line.split(":", 1)[0].strip()
        if key in updates:
            block[i] = f"{key}: {updates[key]}\n"
            seen.add(key)
    for key, value in updates.items():
        if key not in seen:
            block.append(f"{key}: {value}\n")
    doc.path.write_text("".join([lines[0], *block, lines[end], *lines[end + 1:]]), encoding="utf-8")

# ----------------------------------------------------------------------- checks

def check(root: Path, stale_task_days: int = 14, check_drift: bool = True) -> Report:
    report = Report()
    docs = iter_docs(root)
    active_docs = [d for d in docs if not d.is_archive]

    if not docs:
        report.add(WARN, "E0", PLANS, "no plan documents found; nothing to govern")
        check_specs(root, report)  # a specs-only project is still governed
        return report

    # E1: one active document per topic (filename is not trusted, the topic field is)
    by_topic: dict[str, list[Doc]] = {}
    for doc in active_docs:
        if not doc.topic:
            if not doc.meta:
                report.add(ERR, "E1", doc.rel, "no frontmatter: cannot tell whether this plan is authoritative; adopt it (keep or supersede) first")
            else:
                report.add(ERR, "E1", doc.rel, "missing required field: topic")
            continue
        if doc.kind not in KINDS:
            report.add(ERR, "E1", doc.rel, f"missing or invalid kind: {doc.kind!r} (expected topic|task)")
        by_topic.setdefault(doc.topic, []).append(doc)

    for topic, group in by_topic.items():
        topic_docs = [d for d in group if d.kind == "topic"]
        if len(topic_docs) > 1:
            paths = ", ".join(d.rel for d in topic_docs)
            report.add(ERR, "E1", topic, f"topic '{topic}' has {len(topic_docs)} active documents: {paths}")
        if not topic_docs:
            report.add(ERR, "E1", topic, f"topic '{topic}' has task plans but no topic document")

    # E2: archived documents must carry a supersede pointer and a date
    for doc in docs:
        if not doc.is_archive:
            continue
        if doc.status in {"", "active"}:
            report.add(ERR, "E2", doc.rel, f"archived document must not be status {doc.status or '<missing>'}")
        if not doc.superseded_by:
            report.add(ERR, "E2", doc.rel, "archived document is missing superseded_by")
        if not str(doc.meta.get("superseded_at", "")):
            report.add(ERR, "E2", doc.rel, "archived document is missing superseded_at")

    # E3/E4: supersede chain must point at an existing, active document
    index = {d.rel: d for d in docs}
    for doc in docs:
        if not doc.superseded_by:
            continue
        target = index.get(doc.superseded_by)
        if target is None:
            report.add(ERR, "E3", doc.rel, f"superseded_by target does not exist: {doc.superseded_by}")
            continue
        hops = 0
        seen = {doc.rel}
        while target is not None and target.status != "active":
            if target.rel in seen:
                report.add(ERR, "E4", doc.rel, f"supersede cycle through {target.rel}")
                break
            seen.add(target.rel)
            hops += 1
            if hops > 8:
                report.add(ERR, "E4", doc.rel, "supersede chain does not reach an active document within 8 hops")
                break
            target = index.get(target.superseded_by) if target.superseded_by else None
        else:
            if target is None:
                report.add(ERR, "E4", doc.rel, "supersede chain ends without an active document")

    # E5: task plans must target a topic that exists
    topic_names = {d.topic for d in docs if d.kind == "topic"}
    for doc in active_docs:
        if doc.kind == "task" and doc.topic not in topic_names:
            report.add(ERR, "E5", doc.rel, f"task references unknown topic: {doc.topic!r}")

    # W1: open task plans that never got closed
    today = dt.date.today()
    for doc in active_docs:
        if doc.kind != "task" or doc.status not in {"active", "draft"}:
            continue
        opened = str(doc.meta.get("opened", ""))
        try:
            age = (today - dt.date.fromisoformat(opened)).days
        except ValueError:
            report.add(WARN, "W1", doc.rel, "missing or invalid 'opened' date")
            continue
        if age > stale_task_days:
            report.add(WARN, "W1", doc.rel, f"open task plan is {age} days old; close it or archive it")

    # W3: two topic names that look like the same thing (typos / near-duplicates)
    names = sorted({d.topic for d in active_docs if d.kind == "topic" and d.topic})
    for i, left in enumerate(names):
        for right in names[i + 1:]:
            ratio = difflib.SequenceMatcher(None, left, right).ratio()
            if left in right or right in left or ratio >= 0.85:
                report.add(WARN, "W3", f"{left} / {right}", "topic names look like duplicates; merge or rename them")

    # W2: code drift - a declared target changed after the document was last updated
    if check_drift:
        for doc in active_docs:
            if doc.kind != "topic" or doc.status != "active":
                continue
            for target in doc.targets:
                changed = last_git_change(root, target)
                if changed and doc.updated and changed > doc.updated:
                    report.add(WARN, "W2", doc.rel, f"target {target} changed on {changed}, after this document was updated ({doc.updated}); review the doc")

    check_references(root, report)
    check_specs(root, report)
    return report

def discover_projects(root: Path, max_depth: int = 6) -> list[Path]:
    """Directories at or below root that own a docs/plans tree.

    A repo may hold several independent projects (monorepo, bench workspace
    full of reference checkouts). Governing only the outermost one silently
    checks nothing, which is exactly the failure mode this tool is meant to
    prevent, so the projects are enumerated instead.
    """
    root = root.resolve()
    found: list[Path] = []
    for dirpath, dirnames, _ in os.walk(root):
        current = Path(dirpath)
        try:
            depth = len(current.relative_to(root).parts)
        except ValueError:
            dirnames[:] = []
            continue
        dirnames[:] = [
            name for name in dirnames
            if name not in SKIP_DIRS and not name.startswith(".")
        ]
        if (current / PLANS).is_dir() or (current / SPECS).is_dir():
            found.append(current)
        if depth >= max_depth:
            dirnames[:] = []
    return found

def check_tree(root: Path, stale_task_days: int = 14, check_drift: bool = True) -> Report:
    """Check one project, or every project below root if root has no plans.

    The rule is deliberately conservative: a root that owns docs/plans (or
    docs/specs) is *the* project, and nothing below it is scanned separately.
    Only an ungoverned root falls back to discovery, so existing single-project
    repos behave exactly as before.
    """
    root = root.resolve()
    if (root / PLANS).is_dir() or (root / SPECS).is_dir():
        return check(root, stale_task_days=stale_task_days, check_drift=check_drift)

    projects = discover_projects(root)
    if not projects:
        report = Report()
        report.add(WARN, "E0", PLANS, "no plan documents found; nothing to govern")
        return report

    report = Report()
    for project in projects:
        label = project.relative_to(root).as_posix()
        # git history belongs to the repository, not to a nested project
        sub = check(project, stale_task_days=stale_task_days, check_drift=False)
        for finding in sub.findings:
            finding.project = label
            report.findings.append(finding)
    return report

def last_git_change(root: Path, rel_path: str) -> str:
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "log", "-1", "--format=%cs", "--", rel_path],
            capture_output=True, text=True, timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return proc.stdout.strip() if proc.returncode == 0 else ""

# ------------------------------------------------------------------ commands

def require_root(root: Path) -> None:
    if not (root / PLANS).is_dir():
        raise SystemExit(f"{root / PLANS} does not exist; run `planctl init` first")

def cmd_init(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    for sub in (PLANS, TASKS, ARCHIVE):
        (root / sub).mkdir(parents=True, exist_ok=True)
    readme = root / PLANS / "README.md"
    if not readme.exists():
        readme.write_text(
            "# 计划文档\n\n"
            "- `docs/plans/<topic>.md`：主题文档，每个 topic 只允许一份 active。\n"
            "- `docs/plans/tasks/<task>.md`：任务计划，一次性；结束后必须 close 并归档。\n"
            "- `docs/plans/archive/`：被取代或已结束的文档，只读，不得作为开发依据。\n\n"
            "提交前执行 `planctl check`，必须 rc=0。\n",
            encoding="utf-8",
        )
    print(f"initialised {PLANS} in {root}")
    return 0

def cmd_new_topic(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    require_root(root)
    topic = args.topic.strip()
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", topic):
        raise SystemExit("topic must be lowercase letters, digits, dot, dash or underscore")
    for doc in iter_docs(root):
        if doc.topic == topic and not doc.is_archive:
            raise SystemExit(f"topic '{topic}' already has an active document: {doc.rel}")
    path = root / PLANS / f"{topic}.md"
    if path.exists():
        raise SystemExit(f"{path} already exists")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    targets = ", ".join(args.targets or [])
    path.write_text(
        "---\n"
        "kind: topic\n"
        f"topic: {topic}\n"
        "status: active\n"
        "version: 1\n"
        f"updated: {dt.date.today().isoformat()}\n"
        f"targets: [{targets}]\n"
        "merged_from: []\n"
        "---\n"
        f"# {topic}\n\n"
        "## 现行结论\n\n（写这里：现在系统应该怎么行为）\n\n"
        "## 变更记录\n\n"
        f"- {dt.date.today().isoformat()} v1：建立主题文档。\n",
        encoding="utf-8",
    )
    print(f"created {path.relative_to(root).as_posix()}")
    return 0

def cmd_new_task(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    require_root(root)
    topic_docs = [d for d in iter_docs(root) if d.kind == "topic" and d.topic == args.topic and not d.is_archive]
    if not topic_docs:
        raise SystemExit(f"no active topic document for '{args.topic}'; create or fix it first")
    task_id = args.task or f"T-{dt.date.today().isoformat()}-{args.topic}"
    path = root / TASKS / f"{task_id}.md"
    if path.exists():
        raise SystemExit(f"{path} already exists")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    targets = ", ".join(args.targets or [])
    path.write_text(
        "---\n"
        "kind: task\n"
        f"task: {task_id}\n"
        f"topic: {args.topic}\n"
        "status: active\n"
        f"opened: {dt.date.today().isoformat()}\n"
        f"targets: [{targets}]\n"
        "---\n"
        f"# 任务：{task_id}\n\n"
        f"主题文档：{topic_docs[0].rel}\n\n"
        "## 计划\n\n（要改什么、为什么、验收怎么判）\n\n"
        "## 结论\n\n（收工时必须写：实际做了什么、和计划的偏差）\n",
        encoding="utf-8",
    )
    print(f"created {path.relative_to(root).as_posix()}")
    return 0

def cmd_close(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    require_root(root)
    docs = iter_docs(root)
    task = next((d for d in docs if d.kind == "task" and not d.is_archive and str(d.meta.get("task", "")) == args.task), None)
    if task is None:
        raise SystemExit(f"no open task plan found: {args.task}")
    topic_doc = next((d for d in docs if d.kind == "topic" and d.topic == task.topic and not d.is_archive), None)
    if topic_doc is None:
        raise SystemExit(f"topic document missing for '{task.topic}'")
    if args.outcome == "merged" and "（" in task.body.split("## 结论")[-1]:
        raise SystemExit("task has no conclusion yet; write the 结论 section before closing as merged")

    today = dt.date.today().isoformat()
    if args.outcome == "merged":
        version = topic_doc.version + 1
        merged = as_list(topic_doc.meta.get("merged_from")) + [args.task]
        write_meta(topic_doc, {
            "version": str(version),
            "updated": today,
            "merged_from": "[" + ", ".join(merged) + "]",
            "status": "active",
        })
        entry = f"- {today} v{version}：{args.summary or args.task}（来自任务 {args.task}）\n"
        text = topic_doc.path.read_text(encoding="utf-8")
        topic_doc.path.write_text(append_changelog(text, entry), encoding="utf-8")
        extra = {"superseded_by": topic_doc.rel, "merged_into_version": str(version)}
    else:
        extra = {"superseded_by": topic_doc.rel}

    archive_path = root / ARCHIVE / f"{args.task}.md"
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    new_text = task.text
    if "## 结论" not in new_text:
        new_text = new_text.rstrip("\n") + "\n\n## 结论\n\n（未记录）\n"
    archive_path.write_text(new_text, encoding="utf-8")
    task.path.unlink()
    archived = read_doc(archive_path, root)
    write_meta(archived, {
        "status": "closed" if args.outcome == "merged" else "abandoned",
        "outcome": args.outcome,
        "closed": today,
        "superseded_at": today,
        **extra,
    })
    print(f"closed {args.task} as {args.outcome} -> {archive_path.relative_to(root).as_posix()}")
    return 0

NL = chr(10)

def append_changelog(text: str, entry: str) -> str:
    """Append an entry to the 变更记录 section, creating it when missing."""
    marker = "## 变更记录"
    if marker not in text:
        return text.rstrip() + NL + NL + marker + NL + NL + entry + NL
    pos = -1
    for line_start in range(len(text)):
        if text.startswith(marker, line_start) and (line_start == 0 or text[line_start - 1] == NL):
            pos = line_start
            break
    if pos < 0:
        return text.rstrip() + NL + NL + marker + NL + NL + entry + NL
    nxt = text.find(NL + "## ", pos)
    if nxt < 0:
        return text.rstrip() + NL + entry + NL
    return text[:nxt].rstrip() + NL + entry + NL + text[nxt:]

def strip_frontmatter(text: str) -> str:
    match = re.match(r"^---\r?\n.*?\r?\n---\r?\n", text, re.S)
    return text[match.end():] if match else text

def cmd_adopt(args: argparse.Namespace) -> int:
    """Bring an untracked agent-written plan under governance."""
    root = Path(args.root).resolve()
    require_root(root)
    src = (root / args.file).resolve()
    if not src.is_file():
        raise SystemExit(f"file not found: {args.file}")
    try:
        rel = src.relative_to(root).as_posix()
    except ValueError:
        raise SystemExit(f"{args.file} is outside the project root")
    if rel.startswith(ARCHIVE + "/"):
        raise SystemExit("file is already archived")
    # A pre-existing archive directory is immutable: it usually carries an
    # index and an integrity manifest keyed to those exact paths. Moving files
    # out of it silently breaks both. Reference them from an active topic doc
    # instead of relocating them.
    if "archive" in Path(rel).parts[:-1]:
        raise SystemExit(
            f"{rel} already lives inside an archive directory; "
            "leave it there and cite it from the active topic document"
        )
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", args.topic):
        raise SystemExit("topic must be lowercase letters, digits, dot, dash or underscore")

    today = dt.date.today().isoformat()
    body = strip_frontmatter(src.read_text(encoding="utf-8"))
    targets = "[" + ", ".join(args.targets or []) + "]"

    if args.disposition == "superseded":
        if not args.superseded_by:
            raise SystemExit("--superseded-by is required when disposition is superseded")
        if not (root / args.superseded_by).is_file():
            raise SystemExit(f"--superseded-by target does not exist: {args.superseded_by}")
        dest = root / ARCHIVE / f"{src.stem}@{today}.md"
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            raise SystemExit(f"{dest} already exists")
        header = (
            "---" + NL
            + f"kind: {args.kind}" + NL
            + f"topic: {args.topic}" + NL
            + "status: superseded" + NL
            + f"version: {args.version}" + NL
            + f"updated: {args.updated or today}" + NL
            + f"targets: {targets}" + NL
            + f"superseded_by: {args.superseded_by}" + NL
            + f"superseded_at: {today}" + NL
            + "---" + NL
        )
        dest.write_text(header + body.lstrip(), encoding="utf-8")
        src.unlink()
        record_move(root, rel, dest.relative_to(root).as_posix())
        print(f"archived {rel} -> {dest.relative_to(root).as_posix()} (superseded by {args.superseded_by})")
        return 0

    for doc in iter_docs(root):
        if doc.topic == args.topic and not doc.is_archive and doc.kind == "topic":
            raise SystemExit(f"topic '{args.topic}' already has an active document: {doc.rel}")
    header = (
        "---" + NL
        + "kind: topic" + NL
        + f"topic: {args.topic}" + NL
        + "status: active" + NL
        + f"version: {args.version}" + NL
        + f"updated: {args.updated or today}" + NL
        + f"targets: {targets}" + NL
        + "merged_from: []" + NL
        + "---" + NL
    )
    dest = root / PLANS / f"{args.topic}.md"
    # A file already named <topic>.md is the common case in real repos. Refusing
    # it forces people to hand-write frontmatter, which is exactly what adopt
    # exists to avoid. Allow the in-place upgrade; only a *different* file
    # occupying the destination is a conflict.
    if dest.exists() and dest.resolve() != src.resolve():
        raise SystemExit(f"{dest} already exists")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(header + body.lstrip(), encoding="utf-8")
    if src != dest:
        src.unlink()
        record_move(root, rel, dest.relative_to(root).as_posix())
    print(f"adopted {rel} -> {dest.relative_to(root).as_posix()} (active topic document)")
    return 0

LEDGER_NAME = ".planctl-moves.json"


def load_moves(root: Path) -> list[dict]:
    """Read the append-only ledger of documents planctl has relocated."""
    path = root / LEDGER_NAME
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return []
    return [item for item in data if isinstance(item, dict) and item.get("from")]


def record_move(root: Path, old: str, new: str) -> None:
    path = root / LEDGER_NAME
    moves = load_moves(root)
    moves.append({"from": old, "to": new, "at": dt.date.today().isoformat()})
    path.write_text(json.dumps(moves, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def iter_text_files(root: Path):
    """Yield (rel, text) for every scannable file outside skip/archive dirs."""
    root = root.resolve()
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in SCAN_SUFFIXES:
            continue
        if set(path.parts) & SKIP_DIRS:
            continue
        try:
            rel = path.relative_to(root).as_posix()
        except ValueError:
            # symlink or a path above root; resolve only when the fast path fails
            try:
                rel = path.resolve().relative_to(root).as_posix()
            except ValueError:
                continue
        if rel.startswith(ARCHIVE + "/"):
            continue
        try:
            yield rel, path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue


def _relative_to_file(root: Path, target: str, referrer: str) -> str:
    try:
        base = (root / referrer).parent
        return os.path.relpath(str(root / target), start=str(base)).replace(os.sep, "/")
    except (ValueError, OSError):
        return target


def check_references(root: Path, report: Report) -> None:
    """E6/E7/E8: live files must not point at archived or moved documents.
    W4: a markdown link inside a governed plan document does not resolve.

    Every finding is line-scoped, and a line carrying ALLOW_MARK opts out
    explicitly. The marker is the only escape hatch: it is greppable, it
    sits next to the reference it excuses, and it leaves an audit trail.
    """
    docs = iter_docs(root)
    archived = {d.rel: d for d in docs if d.is_archive}
    moves = load_moves(root)
    plan_ref = re.compile(r"docs/plans/[A-Za-z0-9._@/\-]+\.md")
    md_link = re.compile(r"\[[^\]]*\]\(([^)]+)\)")

    for rel, text in iter_text_files(root):
        # The moved path expressed relative to this file cannot change within a
        # file, so resolve it once. Computing it per line turned a real 1,600
        # file workspace into 440k relpath() calls and an 8s hook.
        local_moves = [
            (entry["from"], entry.get("to", ""), _relative_to_file(root, entry["from"], rel))
            for entry in moves
        ] if moves else []
        for lineno, line in enumerate(text.splitlines(), 1):
            if ALLOW_MARK in line:
                continue
            where = f"{rel}:{lineno}"

            for ref in sorted(set(plan_ref.findall(line))):
                if ref in archived:
                    report.add(
                        ERR, "E6", where,
                        f"references archived document {ref} (topic '{archived[ref].topic}'); "
                        f"point at the active document instead",
                    )
                elif not (root / ref).exists():
                    report.add(ERR, "E7", where, f"references a plan document that does not exist: {ref}")

            for old, new, local_old in local_moves:
                if old in line or local_old in line:
                    report.add(
                        ERR, "E8", where,
                        f"references {old}, which planctl moved to {new}; update the reference",
                    )

    for doc in docs:
        if doc.is_archive or not doc.topic:
            continue
        for target in md_link.findall(doc.body):
            target = target.split("#")[0].strip()
            if not target or target.startswith(("http://", "https://", "mailto:")):
                continue
            if not (doc.path.parent / target).exists():
                report.add(WARN, "W4", doc.rel, f"link does not resolve: {target}")


# ----------------------------------------------------------------------- specs
#
# The lifecycle rules above decide *which document is authoritative*. This layer
# turns a document into an executable contract: requirement items carry a stable
# id, an owning author, the code symbols they bind to, and acceptance commands.
#
# The opt-in is structural, not a flag: a repository without docs/specs/ gets
# none of these rules, so every existing behaviour is unchanged byte for byte.
#
# The block syntax is a deliberate subset of the frontmatter parser above
# (key: value, "- item", nested "- key: value") because the single-file,
# zero-dependency constraint outranks the convenience of a real YAML parser.

SPECS = "docs/specs"
SPEC_MAP = ".specmap.json"
SPEC_STATUSES = {"active", "retired", "draft"}
SPEC_OWNERS = {"human", "agent"}
SPEC_REQUIRED = ("id", "status", "owner", "scope")
SPEC_HEAD = re.compile(r"^##\s+((?:REQ|TASK|CON|SPEC)-\d{3})\s*(.*)$")
SPEC_FENCE_OPEN = re.compile(r"^```spec\s*$")
SPEC_FENCE_CLOSE = re.compile(r"^```\s*$")

@dataclass
class SpecItem:
    id: str
    title: str
    doc: str
    line: int
    status: str = ""
    owner: str = ""
    scope: list[str] = field(default_factory=list)
    accept: list[dict] = field(default_factory=list)
    textual: bool = False
    supersedes: str = ""
    body: str = ""

    def where(self) -> str:
        return f"{self.doc}:{self.line}"

def parse_spec_block(lines: list[str]) -> dict[str, object]:
    """Parse one ```spec block into a flat mapping.

    Two shapes are supported, matching the two list kinds this format needs:
      scope:            accept:
        - path#symbol     - id: A1
                            cmd: pytest -q
    """
    meta: dict[str, object] = {}
    current: str | None = None
    current_item: dict[str, object] | None = None
    for raw in lines:
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        stripped = raw.strip()
        indent = len(raw) - len(raw.lstrip())

        if stripped.startswith("- "):
            if not current:
                continue
            payload = stripped[2:].strip()
            if current == "accept":
                if ":" not in payload:
                    continue
                key, value = payload.split(":", 1)
                current_item = {key.strip(): parse_scalar(value)}
                cast = meta.get(current)
                if isinstance(cast, list):
                    cast.append(current_item)
            else:
                current_item = None
                cast = meta.get(current)
                if isinstance(cast, list):
                    cast.append(parse_scalar(payload))
            continue

        if ":" not in stripped:
            continue
        key, value = stripped.split(":", 1)
        key = key.strip()
        value = value.strip()

        if indent == 0:
            current_item = None
            if value:
                meta[key] = parse_scalar(value)
                current = None
            else:
                meta[key] = []
                current = key
            continue

        # indented continuation of the current nested item (cmd / expect / ...)
        if current_item is not None:
            current_item[key] = parse_scalar(value)

    return meta

def _split_spec_fence(chunk: list[str]) -> tuple[list[str], str]:
    """Return (block lines, remaining prose) for the first ```spec fence."""
    block: list[str] = []
    body: list[str] = []
    inside = False
    closed = False
    for line in chunk:
        if not inside and not closed and SPEC_FENCE_OPEN.match(line):
            inside = True
            continue
        if inside:
            if SPEC_FENCE_CLOSE.match(line):
                inside = False
                closed = True
                continue
            block.append(line)
            continue
        body.append(line)
    return block, "\n".join(body).strip()

def parse_spec_doc(doc: Doc) -> list[SpecItem]:
    """Every `## REQ-NNN title` section in one spec document is an item."""
    lines = doc.body.splitlines()
    heads = [i for i, line in enumerate(lines) if SPEC_HEAD.match(line)]
    items: list[SpecItem] = []
    for position, start in enumerate(heads):
        end = heads[position + 1] if position + 1 < len(heads) else len(lines)
        head = SPEC_HEAD.match(lines[start])
        if head is None:  # defensive: heads came from the same regex
            continue
        block, body = _split_spec_fence(lines[start + 1:end])
        meta = parse_spec_block(block)
        items.append(
            SpecItem(
                id=head.group(1),
                title=head.group(2).strip(),
                doc=doc.rel,
                line=start + 1,
                status=str(meta.get("status", "")),
                owner=str(meta.get("owner", "")),
                scope=as_list(meta.get("scope")),
                accept=[entry for entry in (meta.get("accept") or []) if isinstance(entry, dict)],
                textual=str(meta.get("textual", "")).strip().lower() in {"true", "yes", "1"},
                supersedes=str(meta.get("supersedes", "")),
                body=body,
            )
        )
    return items

def iter_spec_docs(root: Path) -> list[Doc]:
    base = root / SPECS
    if not base.is_dir():
        return []
    docs: list[Doc] = []
    for path in sorted(base.rglob("*.md")):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.name.lower() == "readme.md":
            continue
        docs.append(read_doc(path, root))
    return docs

def load_spec_items(root: Path) -> list[SpecItem]:
    items: list[SpecItem] = []
    for doc in iter_spec_docs(root):
        items.extend(parse_spec_doc(doc))
    return items

def _python_definitions(path: Path) -> dict[str, tuple[int, int]] | None:
    """name -> (first line, last line) for module-level and nested definitions."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except (SyntaxError, OSError):
        return None
    found: dict[str, tuple[int, int]] = {}
    for node in ast.walk(tree):
        names: list[str] = []
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names = [node.name]
        elif isinstance(node, ast.Assign):
            names = [t.id for t in node.targets if isinstance(t, ast.Name)]
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names = [node.target.id]
        if not names:
            continue
        start = getattr(node, "lineno", 0)
        end = getattr(node, "end_lineno", None) or start
        for name in names:
            found.setdefault(name, (start, end))
    return found

def symbol_present(path: Path, symbol: str) -> bool:
    if path.suffix == ".py":
        definitions = _python_definitions(path)
        if definitions is not None:
            return symbol in definitions
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return re.search(rf"\b{re.escape(symbol)}\b", text) is not None

def symbol_span(path: Path, symbol: str) -> tuple[int, int] | None:
    if path.suffix != ".py":
        return None
    definitions = _python_definitions(path)
    if definitions is None:
        return None
    return definitions.get(symbol)

def spec_reference(reference: str) -> tuple[str, str]:
    """Split `path#symbol`; the symbol part is optional."""
    path_text, _, symbol = reference.partition("#")
    return path_text.strip(), symbol.strip()

def check_specs(root: Path, report: Report) -> None:
    """L1 (items are well formed) and L2 (items bind to existing code)."""
    if not (root / SPECS).is_dir():
        return

    items = load_spec_items(root)
    if not items:
        report.add(WARN, "E0", SPECS, "docs/specs exists but declares no items")
        return

    by_id: dict[str, list[SpecItem]] = {}
    for item in items:
        by_id.setdefault(item.id, []).append(item)

    # E9: the item itself is well formed and uniquely named
    for item in items:
        missing = [key for key in SPEC_REQUIRED if not getattr(item, key)]
        if missing:
            report.add(ERR, "E9", item.where(), f"{item.id}: missing required field(s): {', '.join(missing)}")
            continue
        if item.status not in SPEC_STATUSES:
            report.add(ERR, "E9", item.where(),
                       f"{item.id}: invalid status {item.status!r} (expected one of {', '.join(sorted(SPEC_STATUSES))})")
        if item.owner not in SPEC_OWNERS:
            report.add(ERR, "E9", item.where(),
                       f"{item.id}: invalid owner {item.owner!r} (expected one of {', '.join(sorted(SPEC_OWNERS))})")
        if item.supersedes:
            targets = by_id.get(item.supersedes)
            if not targets:
                report.add(ERR, "E9", item.where(), f"{item.id}: supersedes unknown id {item.supersedes}")
            elif not any(other.status == "retired" for other in targets):
                report.add(ERR, "E9", item.where(),
                           f"{item.id}: supersedes {item.supersedes} which is not retired")

    for spec_id in sorted(by_id):
        group = by_id[spec_id]
        if len(group) > 1:
            places = " / ".join(item.where() for item in group)
            report.add(ERR, "E9", places, f"{spec_id} defined {len(group)} times")

    # E10: scope points at code that exists, and no symbol has two active owners
    claimed: dict[str, list[str]] = {}
    for item in items:
        for reference in item.scope:
            path_text, symbol = spec_reference(reference)
            if not path_text:
                report.add(ERR, "E10", item.where(), f"{item.id}: empty scope entry {reference!r}")
                continue
            target = root / path_text
            if not target.is_file():
                report.add(ERR, "E10", item.where(), f"{item.id}: scope target does not exist: {reference}")
                continue
            if not symbol:
                continue
            if not symbol_present(target, symbol):
                report.add(ERR, "E10", item.where(),
                           f"{item.id}: symbol {symbol!r} not found in {path_text}")
                continue
            if item.status == "active":
                claimed.setdefault(reference, []).append(item.id)

    for reference, owners in sorted(claimed.items()):
        unique = sorted(set(owners))
        if len(unique) > 1:
            report.add(ERR, "E10", reference,
                       f"symbol declared by {len(unique)} active items: {', '.join(unique)}")

def build_spec_map(root: Path) -> dict[str, object]:
    """The index that L2/E11 need: item -> symbols, symbol -> items, with spans.

    ``symbols`` keeps every item (including retired ones) so the map is a faithful
    picture of the documents. ``active_symbols`` is the subset that may still own
    code, and ``conflicts`` lists symbols claimed twice while active -- retired
    items must not count, or every supersede would look like a collision.
    """
    items = load_spec_items(root)
    index: dict[str, object] = {}
    symbols: dict[str, list[str]] = {}
    active_symbols: dict[str, list[str]] = {}
    for item in items:
        entries: list[dict[str, object]] = []
        for reference in item.scope:
            path_text, symbol = spec_reference(reference)
            span = symbol_span(root / path_text, symbol) if symbol else None
            entries.append({
                "ref": reference,
                "path": path_text,
                "symbol": symbol,
                "lines": list(span) if span else None,
            })
            if symbol:
                symbols.setdefault(reference, []).append(item.id)
                if item.status == "active":
                    active_symbols.setdefault(reference, []).append(item.id)
        index[item.id] = {
            "doc": item.doc,
            "line": item.line,
            "status": item.status,
            "owner": item.owner,
            "scope": entries,
        }
    conflicts = {
        reference: sorted(set(ids))
        for reference, ids in sorted(active_symbols.items())
        if len(set(ids)) > 1
    }
    return {
        "version": 1,
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "items": index,
        "symbols": {ref: sorted(set(ids)) for ref, ids in sorted(symbols.items())},
        "active_symbols": {ref: sorted(set(ids)) for ref, ids in sorted(active_symbols.items())},
        "conflicts": conflicts,
    }


# -------------------------------------------------------------------- triggers
#
# The gate is driven by agent lifecycle hooks, not by good intentions. A hook
# runs when the agent believes it is done, and if the plan graph is inconsistent
# it returns a blocking decision, which re-invokes the agent with the findings
# as its next instruction. Nothing here is advisory: either the agent fixes the
# references or it keeps being resumed.
#
# The one thing a hook must not do is block on debt it inherited. A repo with
# 40 pre-existing findings would make the gate unusable on day one, and the
# usual workaround (turn the gate off) is worse than no gate. So findings are
# fingerprinted, the set present at first run becomes the baseline, and only
# findings outside that set block. Fixing debt shrinks the baseline; it never
# grows, so the gate ratchets in one direction only.

HOOK_DIR = ".planctl-hook"
BASELINE_NAME = "baseline.json"
HOOK_EVENTS = ("Stop", "SubagentStop")

FIX_HINTS = {
    "E1": "补 frontmatter（kind/topic/status/version/updated），或先跑 planctl adopt 把它纳入治理",
    "E2": "归档文档必须 status: superseded，并带 superseded_by 与 superseded_at",
    "E3": "superseded_by 指向的文档不存在，改成当前有效文档的路径",
    "E4": "取代链有环或断头，保证每条链最终落到一份 status: active 的文档",
    "E5": "任务计划引用了不存在的 topic，先建 docs/plans/<topic>.md",
    "E6": "活跃文件引用了 archive 下的旧文档，改指活跃版本；若确属历史记录，行尾加 <!-- planctl:allow 原因 -->",
    "E7": "引用的计划路径已不存在，删掉或改指现存文档",
    "E8": "引用了 planctl 搬动过的旧路径，改用新路径",
}


def fingerprint(finding: Finding) -> str:
    """Stable identity for a finding.

    Line numbers drift after any edit, so they are stripped: otherwise an
    untouched problem would look new on every save and the baseline would
    never match anything.
    """
    where = finding.where
    head, _, tail = where.rpartition(":")
    if head and tail.isdigit():
        where = head
    return f"{finding.project}|{finding.code}|{where}|{finding.message}"


def _hook_path(root: Path) -> Path:
    return root / HOOK_DIR


def load_baseline(root: Path) -> set[str] | None:
    path = _hook_path(root) / BASELINE_NAME
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    known = data.get("known")
    if not isinstance(known, list):
        return None
    return {str(item) for item in known}


def save_baseline(root: Path, known: set[str], note: str = "") -> None:
    path = _hook_path(root) / BASELINE_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "note": note or "pre-existing findings accepted at adoption time; only findings outside this set block the gate",
        "updated": dt.date.today().isoformat(),
        "known": sorted(known),
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _session_file(root: Path, session: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", session)[:64] or "nosession"
    return _hook_path(root) / "sessions" / f"{safe}.json"


def block_count(root: Path, session: str) -> int:
    path = _session_file(root, session)
    try:
        return int(json.loads(path.read_text(encoding="utf-8")).get("blocks", 0))
    except (OSError, ValueError, TypeError, AttributeError):
        return 0


def dedupe_window() -> float:
    try:
        return float(os.environ.get("PLANCTL_BLOCK_DEDUPE", "5"))
    except ValueError:
        return 5.0


def recent_block(root: Path, session: str, window: float = 5.0) -> bool:
    """True when the same stop was already blocked a moment ago.

    The hook may be registered in more than one settings file; without this the
    duplicate invocation would burn the block budget twice as fast and resume
    the agent with the same message twice.
    """
    path = _session_file(root, session)
    try:
        stamp = float(json.loads(path.read_text(encoding="utf-8")).get("last_block_ts", 0))
    except (OSError, ValueError, TypeError, AttributeError):
        return False
    return (dt.datetime.now().timestamp() - stamp) <= window


def bump_block_count(root: Path, session: str) -> int:
    path = _session_file(root, session)
    count = block_count(root, session) + 1
    payload = {"blocks": count, "last_block_ts": dt.datetime.now().timestamp()}
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload) + "\n", encoding="utf-8")
    except OSError:
        pass
    return count


def finding_location(finding: Finding) -> str:
    """Where a finding lives, anchored at the root the user actually passed."""
    if finding.project:
        return f"{finding.project}::{finding.where}"
    return finding.where


def format_block_reason(fresh: list[Finding], limit: int = 8) -> str:
    lines = [
        f"planctl gate: this turn introduced {len(fresh)} new plan-document inconsistency "
        f"(pre-existing debt is baselined and ignored).",
        "",
    ]
    for finding in fresh[:limit]:
        lines.append(f"- [{finding.code}] {finding_location(finding)} {finding.message}")
        hint = FIX_HINTS.get(finding.code)
        if hint:
            lines.append(f"    fix: {hint}")
    if len(fresh) > limit:
        lines.append(f"- ... {len(fresh) - limit} more; run `planctl check` for the full list")
    lines += [
        "",
        "Fix these before stopping: point references at the active document, add the missing",
        "frontmatter, or close/adopt the plan with planctl. Then run `planctl check` until it",
        "reports 0 error. Do not edit .planctl-hook/baseline.json to get past this gate.",
    ]
    return "\n".join(lines)


def _record_invocation(root: Path, session: str, event: str, note: str) -> None:
    """Append one line per hook invocation.

    Measured on the host we deploy to: the turn boundary is dispatched far more
    often than the hook process is spawned (six dispatches, one spawn, in a
    single logged day with a valid configuration). A gate therefore cannot prove
    it *ran* by being installed — only by leaving a trace when it does run. This
    file is that trace; SKIP_DIRS keeps it out of the scan.
    """
    path = _hook_path(root) / "heartbeat.log"
    stamp = dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(f"{stamp} event={event} session={session[:12]} {note}\n")
        if path.stat().st_size > 64_000:
            tail = path.read_text(encoding="utf-8").splitlines()[-200:]
            path.write_text("\n".join(tail) + "\n", encoding="utf-8")
    except OSError:
        pass


def _hook_decide(root: Path, session: str, event: str) -> tuple[int, str]:
    """Return (exit code, one-line outcome for the heartbeat)."""
    if not discover_projects(root):
        return 0, "allow:no-governed-project"

    try:
        report = check_tree(root, check_drift=False)
    except Exception as exc:  # never wedge the agent because the checker broke
        print(f"planctl hook: check failed ({exc}); allowing stop", file=sys.stderr)
        return 0, "allow:check-failed"

    errors = report.errors
    current = {fingerprint(item) for item in errors}

    known = load_baseline(root)
    if known is None:
        save_baseline(root, current, note="auto-created on first hook run")
        print(
            f"planctl hook: baseline created with {len(current)} pre-existing finding(s); "
            f"only new findings block the gate from here on",
            file=sys.stderr,
        )
        return 0, f"allow:baseline-created findings={len(current)}"

    if known - current:
        # Debt got fixed. Shrink the baseline so a re-introduced problem counts
        # as new again instead of hiding behind an old exemption.
        save_baseline(root, current & known, note="auto-pruned as findings were fixed")
        known = current & known

    fresh = [item for item in errors if fingerprint(item) not in known]
    if not fresh:
        return 0, f"allow:no-new-findings findings={len(current)}"

    limit = 3
    try:
        limit = int(os.environ.get("PLANCTL_MAX_BLOCKS", "3"))
    except ValueError:
        pass
    used = block_count(root, session)
    if used >= limit:
        print(
            f"planctl hook: already blocked {used} time(s) this session; allowing stop. "
            f"{len(fresh)} finding(s) still unresolved — see .planctl-hook/OPEN.md",
            file=sys.stderr,
        )
        try:
            target = _hook_path(root) / "OPEN.md"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("# Unresolved planctl findings\n\n" + format_block_reason(fresh, limit=50) + "\n",
                              encoding="utf-8")
        except OSError:
            pass
        return 0, f"allow:budget-exhausted used={used} new={len(fresh)}"

    if not recent_block(root, session, dedupe_window()):
        bump_block_count(root, session)
    reason = format_block_reason(fresh)
    decision = {
        "hookSpecificOutput": {
            "hookEventName": event,
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        },
        # kept for runtimes that only understand the older Stop protocol
        "decision": "block",
        "reason": reason,
    }
    print(json.dumps(decision, ensure_ascii=False))
    return 0, f"deny:new={len(fresh)}"


def cmd_hook(args: argparse.Namespace) -> int:
    """Lifecycle hook body: one JSON decision on stdout, diagnostics on stderr."""
    try:
        payload = json.loads(sys.stdin.read() or "{}")
        if not isinstance(payload, dict):
            payload = {}
    except ValueError:
        payload = {}

    event = str(payload.get("hook_event_name") or args.event or "Stop")
    if event not in HOOK_EVENTS:
        return 0

    root = Path(payload.get("cwd") or args.root).resolve()
    session = str(payload.get("session_id") or "nosession")
    code, note = _hook_decide(root, session, event)
    # Only leave a trace in repositories that opted into governance. A repo with
    # no .planctl-hook state must stay byte-identical after a turn, which is what
    # the silence tests pin down; once installed, silence is no longer acceptable.
    if _hook_path(root).exists():
        _record_invocation(root, session, event, note)
    return code


def cmd_baseline(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    if args.reset:
        known = {fingerprint(item) for item in check_tree(root, check_drift=False).errors}
        save_baseline(root, known, note="reset by hand")
        print(f"baseline reset: {len(known)} finding(s) now treated as pre-existing")
        return 0

    known = load_baseline(root)
    if known is None:
        print("no baseline yet; it is created automatically on the first hook run")
        return 0
    report = check_tree(root, check_drift=False)
    current = {fingerprint(item) for item in report.errors}
    fresh = current - known
    fixed = known - current
    if args.json:
        print(json.dumps({"baselined": sorted(known), "new": sorted(fresh), "fixed": sorted(fixed)},
                         ensure_ascii=False, indent=2))
        return 0
    print(f"baselined (ignored) : {len(known)}")
    print(f"new (would block)   : {len(fresh)}")
    print(f"fixed since baseline: {len(fixed)}")
    for item in sorted(fresh):
        print(f"  + {item}")
    return 0


# The runtime resolves the project settings directory from its product config,
# and that has differed between builds (".codebuddy" is the documented default,
# ".workbuddy" is what the desktop app uses for its own data). Writing only the
# wrong one produces the worst possible failure: a gate that looks installed and
# silently never runs. So both are written, and cmd_hook de-duplicates the
# duplicate invocation instead of letting it consume the block budget twice.
SETTINGS_DIRS = (".codebuddy", ".workbuddy")


def _merge_hook_settings(settings: Path, entries, uninstall: bool) -> str:
    data: dict[str, object] = {}
    if settings.is_file():
        try:
            loaded = json.loads(settings.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        except ValueError:
            return f"skipped {settings} (not valid JSON)"

    hooks = data.get("hooks")
    if not isinstance(hooks, dict):
        hooks = {}
    merged = {name: value for name, value in hooks.items() if name not in HOOK_EVENTS}
    if not uninstall:
        for event in HOOK_EVENTS:
            merged[event] = entries
    data["hooks"] = merged

    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return f"{'uninstalled from' if uninstall else 'installed in'} {settings.as_posix()}"


def cmd_install_hooks(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()

    if not args.uninstall:
        target = root / "tools" / "planctl.py"
        source = Path(__file__).resolve()
        if source != target.resolve():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
            print(f"vendored planctl -> {target.relative_to(root).as_posix()}")

    # Both paths are absolute on purpose. The hook is spawned by the runtime's
    # own shell, which is not necessarily the one used to install, and may be
    # cmd.exe where `${VAR:-default}` is not expansion but literal text. A
    # relative "tools/planctl.py" is equally unsafe because the hook's working
    # directory is not guaranteed to be the repo root.
    interpreter = args.python or sys.executable
    script = root / "tools" / "planctl.py"
    entries = [{
        "hooks": [{
            "type": "command",
            "command": f'"{interpreter}" "{script}" hook',
            "description": "planctl: block the stop until plan documents are consistent",
            "timeout": args.timeout,
        }]
    }]

    # Write every candidate settings dir, not only the ones that exist yet:
    # picking the wrong one yields a gate that looks installed and never runs.
    dirs = args.settings_dir or list(SETTINGS_DIRS)
    for name in dirs:
        print(_merge_hook_settings(root / name / "settings.json", entries, args.uninstall))

    if args.uninstall:
        return 0

    ignore = _hook_path(root) / ".gitignore"
    ignore.parent.mkdir(parents=True, exist_ok=True)
    if not ignore.exists():
        ignore.write_text("sessions/\nOPEN.md\nheartbeat.log\n", encoding="utf-8")

    if not _hook_path(root).joinpath(BASELINE_NAME).exists():
        known = {fingerprint(item) for item in check_tree(root, check_drift=False).errors}
        save_baseline(root, known, note="created at install time")
        print(f"baseline: {len(known)} pre-existing finding(s) will not block")

    print(f"events wired: {', '.join(HOOK_EVENTS)}")
    # Measured, not assumed. The settings files are read by the host, which binds
    # the result to a session at initialisation; and binding is not the same as
    # dispatching. On one logged day with a valid configuration the boundary was
    # dispatched six times and this process was spawned once, with nothing logged
    # for the five misses. So the installer must teach the operator to verify
    # *activation*, not to trust the file it just wrote.
    heartbeat = (_hook_path(root) / "heartbeat.log").relative_to(root).as_posix()
    print("installed is not the same as running. verify activation, do not assume it:")
    print("  1. add a deliberate defect, e.g. a link to a non-existent docs/plans/x.md")
    print("  2. finish the turn — a deny with the finding list means the gate executed")
    print(f"  3. whether it blocks or not, every invocation appends a line to {heartbeat}")
    print("     (a clean repository and a gate that never ran look identical in the transcript)")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    report = check_tree(root, stale_task_days=args.stale_days, check_drift=not args.no_drift)
    if args.json:
        print(json.dumps([f.as_dict() for f in report.findings], ensure_ascii=False, indent=2))
    else:
        for finding in report.findings:
            print(f"  [{finding.level.upper()} {finding.code}] {finding_location(finding)}: {finding.message}")
        print(f"planctl: {len(report.errors)} error(s), {len(report.warnings)} warning(s)")
    if report.errors:
        return 1
    if args.strict and report.warnings:
        return 1
    return 0

SPEC_SKELETON = """# Spec items

Tool never reads prose. Only the fields inside the ```spec fence below are
mechanical; the paragraph after it is for humans and is not parsed.

## REQ-001 Replace me with the first requirement

```spec
id: REQ-001
status: draft
owner: human
textual: false
scope:
  - path/to/module.py#function_name
accept:
  - id: A1
    cmd: pytest -q tests/test_something.py
    expect: rc0
```

One sentence a human can disagree with. Changing this paragraph without
changing `accept` means "no behaviour change", and the agent is then not
allowed to touch code for this item.
"""

def cmd_spec_init(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    topic = (args.topic or "").strip()
    if not re.match(r"^[a-z0-9][a-z0-9._-]*$", topic):
        raise SystemExit(f"invalid topic name: {topic!r} (expected a lower-case slug)")
    base = root / SPECS
    base.mkdir(parents=True, exist_ok=True)
    target = base / f"{topic}.md"
    if target.exists() and not args.force:
        raise SystemExit(f"{target.relative_to(root).as_posix()} already exists (use --force to replace it)")
    target.write_text(SPEC_SKELETON, encoding="utf-8")
    print(f"created {target.relative_to(root).as_posix()}")
    print("next: edit the example item, then `planctl spec-check` and `planctl bind --write`")
    return 0

def cmd_spec_check(args: argparse.Namespace) -> int:
    """L1 + L2 only: never executes an acceptance command."""
    root = Path(args.root).resolve()
    if not (root / SPECS).is_dir():
        print(f"{SPECS} not found under {root.as_posix()}; run `planctl spec-init --topic <t>` first")
        return 0
    report = Report()
    check_specs(root, report)
    if args.json:
        print(json.dumps([finding.as_dict() for finding in report.findings], ensure_ascii=False, indent=2))
    else:
        for finding in report.findings:
            print(f"  [{finding.level.upper()} {finding.code}] {finding_location(finding)}: {finding.message}")
        items = load_spec_items(root)
        active = sum(1 for item in items if item.status == "active")
        print(f"planctl spec: {len(items)} item(s), {active} active, "
              f"{len(report.errors)} error(s), {len(report.warnings)} warning(s)")
    return 1 if report.errors else 0

def cmd_bind(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    if not (root / SPECS).is_dir():
        raise SystemExit(f"{SPECS} not found under {root.as_posix()}")
    data = build_spec_map(root)
    items = data["items"]
    symbols = data["symbols"]
    conflicts = data["conflicts"]
    assert isinstance(items, dict) and isinstance(symbols, dict) and isinstance(conflicts, dict)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        print(f"planctl bind: {len(items)} item(s), {len(symbols)} symbol(s)")
        for reference in sorted(symbols):
            print(f"  {reference} <- {', '.join(symbols[reference])}")
        for reference, owners in sorted(conflicts.items()):
            print(f"  CONFLICT {reference}: {' / '.join(owners)}")
    if args.write:
        target = root / SPEC_MAP
        target.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {target.relative_to(root).as_posix()}")
    return 1 if conflicts else 0

def cmd_list(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    for doc in iter_docs(root):
        scope = "archive" if doc.is_archive else ("task" if doc.kind == "task" else "topic")
        print(f"{scope:8} {doc.status or '-':10} v{doc.version:<3} {doc.rel}")
    return 0

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="planctl", description="lifecycle control for plan documents")
    parser.add_argument("--root", default=".", help="project root (default: cwd)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="create docs/plans layout")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("new-topic", help="create a topic document")
    p.add_argument("--topic", required=True)
    p.add_argument("--targets", nargs="*", default=None)
    p.set_defaults(func=cmd_new_topic)

    p = sub.add_parser("new-task", help="create a task plan under a topic")
    p.add_argument("--topic", required=True)
    p.add_argument("--task", default=None)
    p.add_argument("--targets", nargs="*", default=None)
    p.set_defaults(func=cmd_new_task)

    p = sub.add_parser("close", help="close a task plan and archive it")
    p.add_argument("--task", required=True)
    p.add_argument("--outcome", choices=["merged", "abandoned"], default="merged")
    p.add_argument("--summary", default="")
    p.set_defaults(func=cmd_close)

    p = sub.add_parser("adopt", help="bring an untracked plan under governance (keep or supersede)")
    p.add_argument("--file", required=True)
    p.add_argument("--topic", required=True)
    p.add_argument("--disposition", choices=["keep", "superseded"], required=True)
    p.add_argument("--superseded-by", dest="superseded_by", default="")
    p.add_argument("--kind", choices=["topic", "task"], default="topic")
    p.add_argument("--version", default="1")
    p.add_argument("--updated", default="")
    p.add_argument("--targets", nargs="*", default=None)
    p.set_defaults(func=cmd_adopt)

    p = sub.add_parser("check", help="run the mechanical gate")
    p.add_argument("--json", action="store_true")
    p.add_argument("--strict", action="store_true", help="warnings also fail")
    p.add_argument("--stale-days", type=int, default=14)
    p.add_argument("--no-drift", action="store_true", help="skip the git-based drift hint")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("spec-init", help="create a spec document skeleton (docs/specs)")
    p.add_argument("--topic", required=True)
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_spec_init)

    p = sub.add_parser("spec-check", help="check spec items only (L1/L2, never runs accept)")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_spec_check)

    p = sub.add_parser("bind", help="rebuild .specmap.json (items <-> code symbols)")
    p.add_argument("--write", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_bind)

    p = sub.add_parser("list", help="list documents and their state")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("install-hooks", help="wire the gate into agent lifecycle hooks")
    p.add_argument("--uninstall", action="store_true")
    p.add_argument("--python", default="", help="interpreter to record in the hook command")
    p.add_argument("--timeout", type=int, default=30)
    p.add_argument("--settings-dir", nargs="*", default=None,
                   help="project settings dir(s) to write (default: whichever of .codebuddy/.workbuddy exist)")
    p.set_defaults(func=cmd_install_hooks)

    p = sub.add_parser("baseline", help="inspect or reset which findings the gate ignores")
    p.add_argument("--reset", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_baseline)

    p = sub.add_parser("hook", help="lifecycle hook entry point (reads payload on stdin)")
    p.add_argument("--event", default="Stop")
    p.set_defaults(func=cmd_hook)

    args = parser.parse_args(argv)
    return args.func(args)

if __name__ == "__main__":
    sys.exit(main())
