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
# Per-line opt-out for references that must stay historical (audit records,
# changelogs, quoted past states). Keep it rare: every use is greppable.
ALLOW_MARK = "planctl:allow"
SKIP_DIRS = {".git", ".venv", "node_modules", "__pycache__", ".pytest_cache", "dist", "build"}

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

    def as_dict(self) -> dict[str, str]:
        return {"level": self.level, "code": self.code, "where": self.where, "message": self.message}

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
    if dest.exists():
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
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in SCAN_SUFFIXES:
            continue
        if set(path.parts) & SKIP_DIRS:
            continue
        try:
            rel = path.resolve().relative_to(root.resolve()).as_posix()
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

            for entry in moves:
                old, new = entry["from"], entry.get("to", "")
                if old in line or _relative_to_file(root, old, rel) in line:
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


def cmd_check(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    report = check(root, stale_task_days=args.stale_days, check_drift=not args.no_drift)
    if args.json:
        print(json.dumps([f.as_dict() for f in report.findings], ensure_ascii=False, indent=2))
    else:
        for finding in report.findings:
            print(f"  [{finding.level.upper()} {finding.code}] {finding.where}: {finding.message}")
        print(f"planctl: {len(report.errors)} error(s), {len(report.warnings)} warning(s)")
    if report.errors:
        return 1
    if args.strict and report.warnings:
        return 1
    return 0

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

    p = sub.add_parser("list", help="list documents and their state")
    p.set_defaults(func=cmd_list)

    args = parser.parse_args(argv)
    return args.func(args)

if __name__ == "__main__":
    sys.exit(main())
