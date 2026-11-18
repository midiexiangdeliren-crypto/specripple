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
import hashlib
import os
import json
import re
import shlex
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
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

# Acceptance execution defaults. Defined up here because `check` uses them as
# parameter defaults, which are evaluated when the module is imported.
ACCEPT_TIMEOUT = 120
ACCEPT_JOBS = 4
ACCEPT_RUNNERS = {"whitelist", "shell"}
ACCEPT_RUNNER_DEFAULT = "whitelist"
ACCEPT_ALLOWED_EXECUTABLES = {
    "python", "python3", "py", "pytest", "py.test", "uv", "npm", "npx", "pnpm",
    "yarn", "node", "cargo", "go", "make", "tox", "hatch", "poetry", "ruff", "mypy",
}
ACCEPT_SHELL_TOKENS = {"&&", "||", ";", "|", "&", "<", ">"}

class TransactionError(RuntimeError):
    """A transaction failed and its rollback could not be completed."""


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.txn.tmp")
    try:
        tmp.write_bytes(data)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


class FileTxn:
    """Small multi-file transaction for L0 document writes.

    There is no portable cross-file atomic rename. The honest contract is:
    snapshot every touched path, apply each write/delete atomically, and on
    failure restore the snapshots in reverse order. A crash with the process
    already dead cannot run rollback; the snapshot is in memory, so the next
    invocation sees the last committed file and the gate reports the resulting
    inconsistency. That is still strictly better than sequential direct writes.
    """

    def __init__(self) -> None:
        self._snapshots: dict[Path, bytes | None] = {}
        self._ops: list[tuple[str, Path, bytes | None]] = []
        self._created_dirs: list[Path] = []

    def _remember(self, path: Path) -> None:
        if path in self._snapshots:
            return
        self._snapshots[path] = path.read_bytes() if path.is_file() else None

    def _ensure_parent(self, path: Path) -> None:
        missing: list[Path] = []
        parent = path.parent
        while not parent.exists():
            missing.append(parent)
            parent = parent.parent
        for directory in reversed(missing):
            directory.mkdir()
            self._created_dirs.append(directory)

    def write_text(self, path: Path, text: str) -> "FileTxn":
        self._remember(path)
        self._ops.append(("write", path, text.encode("utf-8")))
        return self

    def delete(self, path: Path) -> "FileTxn":
        self._remember(path)
        if not path.exists():
            raise FileNotFoundError(path)
        self._ops.append(("delete", path, None))
        return self

    def _commit_op(self, op: tuple[str, Path, bytes | None]) -> None:
        kind, path, data = op
        if kind == "write":
            self._ensure_parent(path)
            assert data is not None
            _atomic_write_bytes(path, data)
        else:
            path.unlink()

    def _rollback(self) -> list[str]:
        failures: list[str] = []
        for path, data in reversed(list(self._snapshots.items())):
            try:
                if data is None:
                    if path.exists():
                        path.unlink()
                else:
                    _atomic_write_bytes(path, data)
            except OSError as exc:
                failures.append(f"{path}: {exc}")
        for directory in reversed(self._created_dirs):
            try:
                directory.rmdir()
            except OSError:
                pass
        return failures

    def commit(self) -> None:
        for op in self._ops:
            try:
                self._commit_op(op)
            except Exception as exc:
                failures = self._rollback()
                if failures:
                    raise TransactionError(
                        "transaction failed and rollback was incomplete: " + "; ".join(failures)
                    ) from exc
                raise
        self._ops.clear()
        self._snapshots.clear()
        self._created_dirs.clear()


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

def _as_int(value: object) -> int:
    """Non-negative int or 0: a malformed `budget:` must not crash the gate."""
    try:
        return max(0, int(str(value).strip()))
    except (TypeError, ValueError):
        return 0


def parse_scalar(raw: str) -> object:
    raw = raw.strip()
    if raw.startswith("[") and raw.endswith("]"):
        inner = raw[1:-1].strip()
        if not inner:
            return []
        return [part.strip().strip("'\"") for part in inner.split(",") if part.strip()]
    # Only unwrap a quote pair that encloses the whole value. A shell command
    # such as `"python.exe" -c "print(1)"` starts and ends with a quote without
    # being quoted, and stripping it silently corrupts the command.
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in "\"'" and raw[0] not in raw[1:-1]:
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

def meta_text(text: str, rel: str, updates: dict[str, str]) -> str:
    """Return the document text with frontmatter keys updated, without writing."""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        raise SystemExit(f"{rel}: missing frontmatter")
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
    return "".join([lines[0], *block, lines[end], *lines[end + 1:]])


def write_meta(doc: Doc, updates: dict[str, str]) -> None:
    """Rewrite frontmatter keys in place through the single-file transaction."""
    FileTxn().write_text(doc.path, meta_text(doc.text, doc.rel, updates)).commit()

# ----------------------------------------------------------------------- checks

def check(root: Path, stale_task_days: int = 14, check_drift: bool = True,
          spec_level: str = "l2", accept_timeout: float = ACCEPT_TIMEOUT,
          accept_jobs: int = ACCEPT_JOBS, since: str = "HEAD",
          loc_budget: int | None = None, check_change: bool = True,
          native_tests: str = "", require_accepted: bool = False,
          accept_runner: str = ACCEPT_RUNNER_DEFAULT) -> Report:
    report = Report()
    docs = iter_docs(root)
    active_docs = [d for d in docs if not d.is_archive]

    if not docs:
        report.add(WARN, "E0", PLANS, "no plan documents found; nothing to govern")
        _check_spec_levels(root, report, spec_level, accept_timeout, accept_jobs,
                       since=since, loc_budget=loc_budget, check_change=check_change,
                       native_tests=native_tests, require_accepted=require_accepted,
                       accept_runner=accept_runner)  # a specs-only project is still governed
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
    _check_spec_levels(root, report, spec_level, accept_timeout, accept_jobs,
                       since=since, loc_budget=loc_budget, check_change=check_change,
                       native_tests=native_tests, require_accepted=require_accepted,
                       accept_runner=accept_runner)
    return report

def _check_spec_levels(root: Path, report: Report, spec_level: str,
                       accept_timeout: float = ACCEPT_TIMEOUT,
                       accept_jobs: int = ACCEPT_JOBS,
                       since: str = "HEAD", loc_budget: int | None = None,
                       check_change: bool = True, native_tests: str = "",
                       require_accepted: bool = False,
                       accept_runner: str = ACCEPT_RUNNER_DEFAULT) -> None:
    """L1/L2 always; L3 (which spawns processes) only when asked.

    The default stays at L2 on purpose: `check` runs inside a lifecycle hook,
    and a hook that shells out to a full acceptance suite is a timeout waiting
    to happen. L2 still carries E11/E15/E17/E18, because those are one diff plus
    one AST pass -- milliseconds, and they are the rules a hook most needs.
    """
    if spec_level == "l0":
        return
    check_specs(root, report)
    if spec_level == "l1":
        return
    change_set = check_change_set(root, report, since=since, loc_budget=loc_budget) if check_change else None
    if spec_level == "l3":
        check_evidence(root, report, execute=True, timeout=accept_timeout, jobs=accept_jobs,
                       changed=set(change_set.exec_items) if change_set is not None else None,
                       native_tests=native_tests, runner=accept_runner)
    if require_accepted:
        check_accepted(root, report)

def discover_projects(root: Path, max_depth: int = 6) -> list[Path]:
    """Directories at or below root that own a docs/plans tree.

    A repo may hold several independent projects (monorepo, bench workspace
    full of reference checkouts). Governing only the outermost one silently
    checks nothing, which is exactly the failure mode this tool is meant to
    prevent, so the projects are enumerated instead.

    The traversal is sorted on purpose. `os.walk` yields whatever order the
    filesystem hands back -- directory order on ext4, insertion order on APFS --
    so an unsorted walk makes both the findings and their `where` prefixes differ
    between a laptop and CI. Ordering is not cosmetic here: callers index into
    the first finding, and a report that reorders itself between platforms is a
    report nobody can diff.
    """
    root = root.resolve()
    ignored = load_scan_ignore(root)
    found: list[Path] = []
    for dirpath, dirnames, _ in os.walk(root):
        current = Path(dirpath)
        try:
            depth = len(current.relative_to(root).parts)
        except ValueError:
            dirnames[:] = []
            continue
        rel = current.relative_to(root).as_posix()
        if rel != "." and _scan_ignored(rel, ignored):
            # A tree the project declared non-live is not a project to govern.
            dirnames[:] = []
            continue
        dirnames[:] = sorted(
            name for name in dirnames
            if name not in SKIP_DIRS and not name.startswith(".")
        )
        if (current / PLANS).is_dir() or (current / SPECS).is_dir():
            found.append(current)
        if depth >= max_depth:
            dirnames[:] = []
    return sorted(found)

def check_tree(root: Path, stale_task_days: int = 14, check_drift: bool = True,
               spec_level: str = "l2", accept_timeout: float = ACCEPT_TIMEOUT,
               accept_jobs: int = ACCEPT_JOBS, since: str = "HEAD",
               loc_budget: int | None = None, native_tests: str = "",
               require_accepted: bool = False, accept_runner: str = ACCEPT_RUNNER_DEFAULT) -> Report:
    """Check one project, or every project below root if root has no plans.

    The rule is deliberately conservative: a root that owns docs/plans (or
    docs/specs) is *the* project, and nothing below it is scanned separately.
    Only an ungoverned root falls back to discovery, so existing single-project
    repos behave exactly as before.
    """
    root = root.resolve()
    if (root / PLANS).is_dir() or (root / SPECS).is_dir():
        return check(root, stale_task_days=stale_task_days, check_drift=check_drift,
                     spec_level=spec_level, accept_timeout=accept_timeout, accept_jobs=accept_jobs,
                     since=since, loc_budget=loc_budget, native_tests=native_tests,
                     require_accepted=require_accepted, accept_runner=accept_runner)

    projects = discover_projects(root)
    if not projects:
        report = Report()
        report.add(WARN, "E0", PLANS, "no plan documents found; nothing to govern")
        return report

    report = Report()
    for project in projects:
        label = project.relative_to(root).as_posix()
        # git history belongs to the repository, not to a nested project
        sub = check(project, stale_task_days=stale_task_days, check_drift=False,
                    spec_level=spec_level, accept_timeout=accept_timeout, accept_jobs=accept_jobs,
                    check_change=False, native_tests=native_tests, require_accepted=require_accepted,
                    accept_runner=accept_runner)
        for finding in sub.findings:
            finding.project = label
            report.findings.append(finding)
    return report

def last_git_change(root: Path, rel_path: str) -> str:
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "log", "-1", "--format=%cs", "--", rel_path],
            capture_output=True, text=True, encoding="utf-8", timeout=10,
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

CONCLUSION_PLACEHOLDER = "（收工时必须写：实际做了什么、和计划的偏差）"


def conclusion_text(body: str) -> str:
    """Return the text under a '## 结论' heading, up to the next '## ' heading.

    The heading is matched as a whole line: prose may legitimately mention
    `## 结论` inside backticks while explaining the rule.
    """
    heading = re.search(r"(?m)^## 结论[ \t]*$", body)
    if heading is None:
        return ""
    rest = body[heading.end():]
    following = re.search(r"(?m)^## ", rest)
    if following is not None:
        rest = rest[:following.start()]
    return rest.strip()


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
    if args.outcome == "merged":
        conclusion = conclusion_text(task.body)
        if not conclusion or CONCLUSION_PLACEHOLDER in conclusion:
            raise SystemExit("task has no conclusion yet; write the conclusion section before closing as merged")

    today = dt.date.today().isoformat()
    topic_text: str | None = None
    if args.outcome == "merged":
        version = topic_doc.version + 1
        merged = as_list(topic_doc.meta.get("merged_from")) + [args.task]
        topic_text = meta_text(topic_doc.text, topic_doc.rel, {
            "version": str(version),
            "updated": today,
            "merged_from": "[" + ", ".join(merged) + "]",
            "status": "active",
        })
        entry = f"- {today} v{version}：{args.summary or args.task}（来自任务 {args.task}）\n"
        topic_text = append_changelog(topic_text, entry)
        extra = {"superseded_by": topic_doc.rel, "merged_into_version": str(version)}
    else:
        extra = {"superseded_by": topic_doc.rel}

    archive_path = root / ARCHIVE / f"{args.task}.md"
    new_text = task.text
    if "## 结论" not in new_text:
        new_text = new_text.rstrip("\n") + "\n\n## 结论\n\n（未记录）\n"
    archive_text = meta_text(new_text, archive_path.relative_to(root).as_posix(), {
        "status": "closed" if args.outcome == "merged" else "abandoned",
        "outcome": args.outcome,
        "closed": today,
        "superseded_at": today,
        **extra,
    })

    txn = FileTxn()
    if topic_text is not None:
        txn.write_text(topic_doc.path, topic_text)
    txn.write_text(archive_path, archive_text)
    txn.delete(task.path)
    txn.commit()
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
        dest_text = header + body.lstrip()
        dest_rel = dest.relative_to(root).as_posix()
        txn = FileTxn().write_text(dest, dest_text).delete(src)
        txn.write_text(root / LEDGER_NAME, moves_text(root, rel, dest_rel)).commit()
        print(f"archived {rel} -> {dest_rel} (superseded by {args.superseded_by})")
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
    dest_text = header + body.lstrip()
    dest_rel = dest.relative_to(root).as_posix()
    txn = FileTxn().write_text(dest, dest_text)
    if src != dest:
        txn.delete(src)
        txn.write_text(root / LEDGER_NAME, moves_text(root, rel, dest_rel))
    txn.commit()
    print(f"adopted {rel} -> {dest_rel} (active topic document)")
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


def moves_text(root: Path, old: str, new: str) -> str:
    moves = load_moves(root)
    moves.append({"from": old, "to": new, "at": dt.date.today().isoformat()})
    return json.dumps(moves, ensure_ascii=False, indent=2) + "\n"


def record_move(root: Path, old: str, new: str) -> None:
    FileTxn().write_text(root / LEDGER_NAME, moves_text(root, old, new)).commit()


SCAN_IGNORE = ".planctlignore"

def load_scan_ignore(root: Path) -> list[str]:
    """Root-relative prefixes the project declares non-live in `.planctlignore`.

    A gate that reads its own test fixtures and experiment substrates as live
    references cannot be switched on in a repository that keeps any -- observed
    on 2026-10-30, the first day docs/plans existed at this repository's root.
    Only the reference scan and project discovery consult this file; the plan
    and spec trees are always read, because an authoritative document cannot be
    ignored.
    """
    try:
        text = (root / SCAN_IGNORE).read_text(encoding="utf-8")
    except OSError:
        return []
    prefixes: list[str] = []
    for line in text.splitlines():
        entry = line.split("#", 1)[0].strip().strip("/")
        if entry:
            prefixes.append(entry)
    return prefixes

def _scan_ignored(rel: str, prefixes: list[str]) -> bool:
    return any(rel == prefix or rel.startswith(prefix + "/") for prefix in prefixes)

def iter_text_files(root: Path):
    """Yield (rel, text) for every scannable live file outside skip/archive dirs."""
    root = root.resolve()
    ignored = load_scan_ignore(root)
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
        # Hidden directories are local state: .git, .venv, .pytest-tmp*, .workbuddy.
        # A file inside one of them is never a live reference.
        if any(part.startswith(".") for part in rel.split("/")[:-1]):
            continue
        if rel.startswith(ARCHIVE + "/") or _scan_ignored(rel, ignored):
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
    budget: int = 0
    body: str = ""
    declared_id: str = ""  # the explicit id inside the fence; the heading is only the index key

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
    return parse_spec_items_text(doc.body, doc.rel)

def parse_spec_items_text(body: str, rel: str) -> list[SpecItem]:
    """Same parser, from raw text -- needed to read the committed version too."""
    lines = body.splitlines()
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
                doc=rel,
                line=start + 1,
                status=str(meta.get("status", "")),
                owner=str(meta.get("owner", "")),
                scope=as_list(meta.get("scope")),
                accept=[entry for entry in (meta.get("accept") or []) if isinstance(entry, dict)],
                textual=str(meta.get("textual", "")).strip().lower() in {"true", "yes", "1"},
                supersedes=str(meta.get("supersedes", "")),
                budget=_as_int(meta.get("budget")),
                body=body,
                declared_id=str(meta.get("id", "")),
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

def check_specs(root: Path, report: Report, only_doc: str | None = None) -> None:
    """L1 (items are well formed) and L2 (items bind to existing code).

    ``only_doc`` restricts *reporting* to one document, which is what `freeze`
    needs: it may freeze topic A while topic B is still broken.
    """
    if not (root / SPECS).is_dir():
        return

    items = load_spec_items(root)
    if not items:
        report.add(WARN, "E0", SPECS, "docs/specs exists but declares no items")
        return

    by_id: dict[str, list[SpecItem]] = {}
    for item in items:
        by_id.setdefault(item.id, []).append(item)

    scoped = [item for item in items if only_doc is None or item.doc == only_doc]

    # E9: the item itself is well formed and uniquely named
    for item in scoped:
        missing = [
            key for key in SPEC_REQUIRED
            if not (item.declared_id if key == "id" else getattr(item, key))
        ]
        if missing:
            report.add(ERR, "E9", item.where(), f"{item.id}: missing required field(s): {', '.join(missing)}")
            continue
        if item.declared_id != item.id:
            report.add(ERR, "E9", item.where(),
                       f"heading id {item.id} does not match fenced id {item.declared_id}")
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

    duplicate_ids = {
        spec_id for spec_id, group in by_id.items()
        if len(group) > 1 and (only_doc is None or any(item.doc == only_doc for item in group))
    }
    for spec_id in sorted(duplicate_ids):
        group = by_id[spec_id]
        places = " / ".join(item.where() for item in group)
        report.add(ERR, "E9", places, f"{spec_id} defined {len(group)} times")

    # E10: scope points at code that exists, and no symbol has two active owners
    claimed: dict[str, list[str]] = {}
    for item in items:
        if item.status != "active":
            continue
        for reference in item.scope:
            if spec_reference(reference)[0]:
                claimed.setdefault(reference, []).append(item.id)

    scoped_ids = {item.id for item in scoped}
    for item in scoped:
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

    for reference, owners in sorted(claimed.items()):
        unique = sorted(set(owners))
        if len(unique) < 2:
            continue
        if only_doc is not None and not (scoped_ids & set(unique)):
            continue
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


# ---------------------------------------------------------------- change set
#
# E11 / E15 / E17 / E18 all read the same evidence: one `git diff`. Together
# they answer one question -- did this turn move code, and was it the code the
# spec asked for. Everything here is a line range or an AST string; there is no
# semantic judgement, which is exactly what makes the answer usable as a gate.
#
# The load-bearing distinction is item classification. An item whose accept or
# scope changed is an `exec` item: it is the only kind of change that can
# justify touching code. A prose-only edit cannot, and neither can an item that
# was never re-frozen, because in both cases nothing executable moved.

# Documentation is the input to the gate, not code under it. Lock files are
# excluded too: they are handled by E14, and a legitimate `freeze` would
# otherwise look like an out-of-scope edit.
CODE_SKIP_PREFIXES = ("docs/", ".planctl-hook/", ".git/", ".venv/", "node_modules/", "dist/")

# Reports are written by the gate itself. `review` rewrites REVIEW.md and
# `delta` rewrites SPEC-DELTA.md on every run, so treating them as code makes
# the gate fail on its own output -- observed in CI: the `review` step ran, and
# the `check --level l2` step that followed reported E11 against REVIEW.md.
# A generated file cannot be evidence of an unrequested code change.
GENERATED_FILES = {"REVIEW.md", "SPEC-DELTA.md"}

# Prose is not code, wherever it lives. Only the `docs/` prefix used to be
# excluded, so editing a design note under planctl/ counted as an unrequested
# code change (E11) -- a documentation edit being blocked by a code-scope rule.
PROSE_SUFFIXES = (".md", ".markdown", ".rst", ".txt", ".tex")

# Repository hygiene: these change how tools behave around the repo, not how the
# program behaves. Editing .gitignore used to count as an unrequested code change.
HYGIENE_FILES = {".gitignore", ".gitattributes", ".editorconfig", ".planctlignore"}

PROTECTED_FILES = {
    "pyproject.toml", "setup.py", "setup.cfg", "requirements.txt", "requirements-dev.txt",
    "package.json", "poetry.lock", "uv.lock", "Pipfile", "Pipfile.lock",
    "Cargo.toml", "go.mod", "go.sum", ".gitlab-ci.yml",
}
PROTECTED_PREFIXES = (".github/workflows/", "migrations/", "alembic/")
LOC_FLOOR = 40          # B2: a turn that changes nothing still gets room to breathe
LOC_PER_ITEM = 40       # B2: budget grows with the number of exec items, not with ambition
REWRITE_RATIO = 0.40    # B3: deleting this much of a file is a rewrite, not an edit
REWRITE_MIN_LINES = 20  # B3: below this a "rewrite" is just a small file
MAX_HUNKS_REPORTED = 6

HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")

@dataclass
class Hunk:
    start: int          # first line in the new file
    count: int          # lines the new file has in this range (0 = pure deletion)
    added: int = 0
    removed: int = 0

    def span(self) -> tuple[int, int]:
        """Line range in the *new* file. Pure deletions collapse to a point."""
        if self.count <= 0:
            anchor = max(1, self.start)
            return anchor, anchor
        return self.start, self.start + self.count - 1

    def label(self) -> str:
        low, high = self.span()
        return str(low) if low == high else f"{low}-{high}"

@dataclass
class FileChange:
    path: str
    status: str = "modified"   # modified | added | deleted | renamed
    added: int = 0
    removed: int = 0
    hunks: list[Hunk] = field(default_factory=list)
    binary: bool = False
    old_path: str = ""

@dataclass
class ChangeSet:
    changes: list[FileChange] = field(default_factory=list)
    exec_items: list[str] = field(default_factory=list)
    textual_items: list[str] = field(default_factory=list)
    unsupported_items: list[str] = field(default_factory=list)
    allowed_spans: dict[str, list[tuple[int, int]]] = field(default_factory=dict)
    other_spans: dict[str, list[tuple[int, int, str]]] = field(default_factory=dict)
    declared_by: dict[str, list[str]] = field(default_factory=dict)
    delta_loc: int = 0
    budget: int = LOC_FLOOR
    git_ok: bool = True
    frozen: bool = False
    since: str = "HEAD"

    def code_changes(self) -> list[FileChange]:
        return [change for change in self.changes if is_code_path(change.path)]

    def touched_locks(self) -> list[str]:
        return [change.path for change in self.changes if change.path.endswith(LOCK_SUFFIX)]

def _normalize_path(path: str) -> str:
    """Strip a leading "./" and nothing else.

    `lstrip("./")` was the previous idiom, and it ate the leading dot of every
    dotfile: ".gitignore" became "gitignore", so HYGIENE_FILES never matched and
    ".github/workflows/ci.yml" stopped looking like a protected prefix either.
    """
    normalized = path.replace("\\", "/")
    while normalized.startswith("./"):
        normalized = normalized[2:]
    return normalized


def is_code_path(path: str) -> bool:
    normalized = _normalize_path(path)
    if not normalized:
        return False
    # `bind --write` rewrites the root binding index the same way `review`
    # rewrites REVIEW.md: it is the gate's own output, so it cannot be evidence
    # of an unrequested edit. Observed locally (2026-10-30): `bind` after adding
    # an item, then `check --level l2` -> E11 against .specmap.json. Only the
    # repository-root file is excluded -- planctl never writes a nested copy.
    if normalized == SPEC_MAP:
        return False
    name = normalized.rsplit("/", 1)[-1]
    if name in GENERATED_FILES or name in HYGIENE_FILES:
        return False
    if normalized.lower().endswith(PROSE_SUFFIXES):
        return False
    if any(normalized.startswith(prefix) for prefix in CODE_SKIP_PREFIXES):
        return False
    return not normalized.endswith(LOCK_SUFFIX)

def protected_reason(path: str) -> str:
    """B4: paths that are read-only unless an item claims them explicitly."""
    normalized = _normalize_path(path)
    name = normalized.rsplit("/", 1)[-1]
    if name in PROTECTED_FILES:
        return "dependency manifest"
    if any(normalized.startswith(prefix) for prefix in PROTECTED_PREFIXES):
        return "CI or migration config"
    if name == "__init__.py":
        return "public export surface"
    return ""

def git_output(root: Path, *args: str, timeout: float = 30) -> tuple[int, str]:
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True, text=True, encoding="utf-8", timeout=timeout, errors="replace",
        )
    except (OSError, subprocess.SubprocessError):
        return 127, ""
    return proc.returncode, proc.stdout or ""

def parse_unified_diff(text: str) -> list[FileChange]:
    """Parse `git diff --unified=0` into per-file hunks.

    Only two things are needed downstream: which lines the new file has, and how
    many lines moved. Both are in the hunk headers, so no diff library is needed
    and nothing depends on git's wording for the diff body.
    """
    changes: list[FileChange] = []
    current: FileChange | None = None
    for line in text.splitlines():
        if line.startswith("diff --git "):
            if current is not None and current.path:
                changes.append(current)
            current = FileChange(path="")
            continue
        if current is None:
            continue
        if line.startswith("new file mode"):
            current.status = "added"
        elif line.startswith("deleted file mode"):
            current.status = "deleted"
        elif line.startswith("rename from "):
            current.old_path = line[len("rename from "):].strip()
        elif line.startswith("rename to "):
            current.path = line[len("rename to "):].strip()
            current.status = "renamed"
        elif line.startswith("--- "):
            target = line[4:].strip()
            if target != "/dev/null":
                current.old_path = target[2:] if target.startswith("a/") else target
        elif line.startswith("+++ "):
            target = line[4:].strip()
            if target == "/dev/null":
                # A deleted file has no new path, so the old one is the identity.
                current.status = "deleted"
                current.path = current.path or current.old_path
            else:
                current.path = target[2:] if target.startswith("b/") else target
        elif line.startswith("@@ "):
            match = HUNK_RE.match(line)
            if match:
                count = int(match.group(2)) if match.group(2) is not None else 1
                current.hunks.append(Hunk(start=int(match.group(1)), count=count))
        elif line.startswith("Binary files ") or line == "GIT binary patch":
            current.binary = True
        elif line.startswith("+") and not line.startswith("+++"):
            current.added += 1
            if current.hunks:
                current.hunks[-1].added += 1
        elif line.startswith("-") and not line.startswith("---"):
            current.removed += 1
            if current.hunks:
                current.hunks[-1].removed += 1
    if current is not None and current.path:
        changes.append(current)
    return changes

def git_toplevel(root: Path) -> Path | None:
    """The repository this directory belongs to, if any."""
    code, text = git_output(root, "rev-parse", "--show-toplevel")
    if code != 0 or not text.strip():
        return None
    try:
        return Path(text.strip()).resolve()
    except OSError:
        return None

def is_repo_root(root: Path) -> bool:
    """True only when this directory *is* the repository root.

    A project nested inside someone else's repository must not read the outer
    `git diff`: the paths in it are relative to the outer root, `git show` would
    look in the wrong place, and the change set would include unrelated work.
    Nested projects fall back to the lock baseline, which is weaker but honest
    rather than wrong.
    """
    top = git_toplevel(root)
    return top is not None and top == root.resolve()

def _untracked_changes(root: Path) -> list[FileChange] | None:
    """Whole-file additions invisible to `git diff`; None means incomplete evidence."""
    code, text = git_output(root, "ls-files", "--others", "--exclude-standard", "-z", "--")
    if code != 0:
        return None
    changes: list[FileChange] = []
    for rel in sorted(path for path in text.split("\0") if path):
        path = _normalize_path(rel)
        target = root / path
        try:
            # A symlink's blob is its target text, not the contents of the file it
            # points at. Never follow an untracked link outside the repository.
            data = os.fsencode(os.readlink(target)) if target.is_symlink() else target.read_bytes()
        except OSError:
            return None
        binary = b"\0" in data
        line_count = 0 if binary else len(data.decode("utf-8", errors="replace").splitlines())
        changes.append(FileChange(
            path=path,
            status="added",
            added=line_count,
            # Even an empty text file gets a hunk: zero ΔLOC must not make an
            # unauthorized new code file disappear from E11/E15.
            hunks=[] if binary else [Hunk(start=1, count=line_count, added=line_count)],
            binary=binary,
        ))
    return changes


def collect_changes(root: Path, since: str = "HEAD") -> tuple[list[FileChange], bool]:
    if not is_repo_root(root):
        return [], False
    code, text = git_output(root, "diff", "--unified=0", "--no-color", "--no-ext-diff",
                            "--find-renames", since)
    if code != 0:
        return [], False
    untracked = _untracked_changes(root)
    if untracked is None:
        return [], False
    return parse_unified_diff(text) + untracked, True

def ref_source(root: Path, ref: str, path: str) -> str | None:
    """One file as of `ref`, or None when it is new there or git failed."""
    if not is_repo_root(root):
        return None
    code, text = git_output(root, "show", f"{ref}:{path}")
    return text if code == 0 else None

def head_source(root: Path, path: str) -> str | None:
    """The committed version of a file, or None when it is new or git failed."""
    return ref_source(root, "HEAD", path)


# ------------------------------------------------------------------- evidence
#
# L3 exists because a field is not a fact. An item is not verified because it
# has an `accept`, and certainly not because an agent wrote one: it is verified
# when a command ran, produced the expected result, and demonstrably read the
# code the item claims to govern. Anything short of that is reported as
# `unverified` -- never as `pass`.
#
# The other half is freezing. In the study this replaces, the reason the gate
# could not see injected drift was that the assertion itself was written by the
# agent at run time, so "widening the assertion" was indistinguishable from
# "fixing the code". A digest in `lock.json` makes that move a visible act: it
# changes the spec, and a spec change needs a human to re-freeze it.

LOCK_VERSION = 1
LOCK_SUFFIX = ".lock.json"
EVIDENCE_NAME = "evidence.json"
# Baseline is for inherited debt. These codes describe a present fact (the
# accept fails, the assertion was edited, or the evidence is stale), and
# exempting them would mean permanently tolerating a violated spec.
NO_BASELINE_CODES = {"E12", "E14", "E16", "E19"}

@dataclass
class AcceptRun:
    item: str
    accept: str
    cmd: str
    expect: str = "rc0"
    rc: int | None = None
    seconds: float = 0.0
    timed_out: bool = False
    output: str = ""
    # The budget this run was given. Without it a timeout message can only
    # report elapsed time, which reads like "the limit was 137.6s".
    budget: float | None = None
    touched: list[str] = field(default_factory=list)
    hit: str = ""
    ran: bool = False
    note: str = ""
    collected: list[str] = field(default_factory=list)
    witnesses: dict[str, str] = field(default_factory=dict)
    # Output tail, captured only when the run failed. describe_run keeps one
    # line and the evidence snapshot keeps none, so a flaky accept failure is
    # undiagnosable after the fact: the text that named the actual error is
    # gone by the time anyone looks. A failed run therefore carries its own
    # last lines into evidence and the REVIEW table.
    tail: str = ""

def output_tail(output: str, max_lines: int = 60, max_chars: int = 8000) -> str:
    """Last `max_lines` non-empty-stripped lines of `output`, capped by chars.

    Truncation is marked so a reader can tell a complete tail from a clipped
    one; an unmarked long tail would invite reading the cap as the whole story.
    """
    lines = [line for line in output.strip().splitlines() if line.strip()]
    picked = lines[-max_lines:]
    dropped = len(lines) - len(picked)
    text = "\n".join(picked)
    if len(text) > max_chars:
        text = text[-max_chars:]
        dropped += 1  # char cap clipped the head of the picked block
    if dropped:
        text = f"[output truncated, last {len(picked)} line(s)]\n{text}"
    return text

@dataclass
class ItemEvidence:
    item: SpecItem
    state: str = "unverified"  # verified | failed | unverified | pending-approval
    reason: str = ""
    runs: list[AcceptRun] = field(default_factory=list)
    frozen_state: str = ""     # frozen | unfrozen | changed | no-lock
    witnesses: dict[str, str] = field(default_factory=dict)

@dataclass
class EvidenceBundle:
    evidence: list[ItemEvidence] = field(default_factory=list)
    numbers: dict[str, object] = field(default_factory=dict)
    frozen: dict[str, dict] = field(default_factory=dict)

def sha(text: str) -> str:
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]

def canonical(obj: object) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))

def accept_canonical(entries: list[dict]) -> list[dict]:
    """The part of an accept that counts as its identity: id, command, expectation."""
    out: list[dict] = []
    for entry in entries:
        out.append({
            "id": str(entry.get("id", "") or ""),
            "cmd": str(entry.get("cmd", "") or ""),
            "expect": str(entry.get("expect", "") or "rc0"),
        })
    return out

def _signature_text(path: Path, symbol: str) -> str:
    """A minimal, whitespace-insensitive signature: enough to spot a contract change."""
    if path.suffix != ".py":
        return ""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except (SyntaxError, OSError):
        return ""
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == symbol:
            try:
                args = ast.unparse(node.args)
                ret = f" -> {ast.unparse(node.returns)}" if node.returns else ""
            except Exception:  # unparse can fail on exotic annotations; degrade to "unknown"
                return ""
            return f"def {symbol}({args}){ret}"
        if isinstance(node, ast.ClassDef) and node.name == symbol:
            try:
                bases = ", ".join(ast.unparse(base) for base in node.bases)
            except Exception:
                return ""
            return f"class {symbol}({bases})"
    return ""

def item_snapshot(root: Path, item: SpecItem) -> dict:
    accept = accept_canonical(item.accept)
    signatures: dict[str, str] = {}
    for reference in item.scope:
        path_text, symbol = spec_reference(reference)
        if not symbol:
            continue
        text = _signature_text(root / path_text, symbol)
        if text:
            signatures[reference] = sha(text)
    return {
        "status": item.status,
        "owner": item.owner,
        "scope": list(item.scope),
        "accept": accept,
        "accept_digest": sha(canonical(accept)),
        # Prose is normalised before hashing: reflowing a paragraph is not a change.
        "body_digest": sha(" ".join(item.body.split())),
        "signatures": signatures,
    }

def spec_topic(rel: str) -> str:
    return Path(rel).stem

def lock_path(root: Path, topic: str) -> Path:
    return root / SPECS / f"{topic}{LOCK_SUFFIX}"

def load_lock(root: Path, topic: str) -> dict | None:
    target = lock_path(root, topic)
    if not target.is_file():
        return None
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None

def build_lock(root: Path, doc: Doc, items: list[SpecItem],
               witnesses: dict[str, dict[str, str]] | None = None) -> dict:
    topic = spec_topic(doc.rel)
    frozen: dict[str, dict] = {}
    for item in items:
        if item.status == "draft":
            continue  # drafts are not binding, so there is nothing to protect
        frozen[item.id] = item_snapshot(root, item)
    return {
        "version": LOCK_VERSION,
        "topic": topic,
        "doc": doc.rel,
        "frozen_at": dt.datetime.now().isoformat(timespec="seconds"),
        "items": frozen,
        "witnesses": {spec_id: dict(paths) for spec_id, paths in (witnesses or {}).items() if paths},
    }

def _accept_env(basetemp: str = "") -> dict[str, str]:
    env = dict(os.environ)
    env["PLANCTL_ACCEPT"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    # PYTHONIOENCODING is deliberately left alone: forcing utf-8 on a cp936
    # console produces mojibake the moment a command fails, which is exactly
    # when the captured text is supposed to be readable.
    if basetemp:
        # The project pins a fixed --basetemp in addopts because the Windows
        # sandbox cannot write the system temp directory. A fixed path makes
        # back-to-back accepts share one directory, and pytest wipes basetemp on
        # entry: the second run then deletes the first one's tmp_path tree, and
        # every test that touches tmp_path errors instead of failing. That is
        # how a green suite once reported 276 errors. Each command now gets its
        # own directory; an explicit --basetemp on the command line still wins,
        # because pytest applies PYTEST_ADDOPTS before argv.
        prior = env.get("PYTEST_ADDOPTS", "").strip()
        env["PYTEST_ADDOPTS"] = f"{prior} --basetemp={basetemp}".strip()
    return env

def _split_accept_command(cmd: str) -> list[str]:
    """Split a command without invoking a shell, keeping Windows paths intact."""
    try:
        if os.name == "nt":
            lexer = shlex.shlex(cmd, posix=False)
            lexer.whitespace_split = True
            lexer.commenters = ""
            raw = list(lexer)
            return [
                token[1:-1]
                if len(token) >= 2 and token[0] == token[-1] and token[0] in "\"'"
                else token
                for token in raw
            ]
        return shlex.split(cmd, posix=True)
    except ValueError:
        return []


def _accept_argv(cmd: str) -> tuple[list[str] | None, str]:
    """Return argv or a reason the command cannot run in whitelist mode."""
    argv = _split_accept_command(cmd)
    if not argv:
        return None, "empty or unparsable command"
    if any(token in ACCEPT_SHELL_TOKENS for token in argv):
        return None, "shell operators are not allowed"
    name = Path(argv[0].replace("\\", "/")).name.lower()
    if name.endswith(".exe"):
        name = name[:-4]
    if name not in ACCEPT_ALLOWED_EXECUTABLES:
        return None, f"executable {argv[0]!r} is not in the accept whitelist"
    return argv, ""


def _explicit_basetemp(cmd: str) -> str:
    """The `--basetemp=X` a command names for itself, if any.

    Unlike the private stamp below, this path survives the run (pytest leaves
    it behind by design), so the *next* run starts by wiping it.
    """
    for token in cmd.split():
        if token.startswith("--basetemp="):
            return token[len("--basetemp="):].strip("'\"")
    return ""

def _rmtree_quietly(target: Path, retries: int = 2) -> None:
    """Remove a directory, treating every failure as a warning, not a crash.

    The host's bulk-delete guard can raise out of `shutil.rmtree` even when
    `ignore_errors=True` (it replaces the function, not the error report), and
    a cleanup failure in a finally block would crash the whole review. A left
    directory is harmless; a dead review is not.
    """
    for _ in range(max(1, retries)):
        try:
            shutil.rmtree(target, ignore_errors=True)
        except OSError:
            pass
        if not target.exists():
            return
        time.sleep(0.1)

def run_accept(root: Path, cmd: str, timeout: float = ACCEPT_TIMEOUT,
               runner: str = ACCEPT_RUNNER_DEFAULT) -> tuple[int, float, bool, str]:
    """Run one acceptance command in the project root. Returns (rc, seconds, timed_out, output).

    The default runner never hands the command to a shell. This is a guardrail
    against accidental arbitrary commands, not a sandbox: an allowed interpreter
    can still run project code (and an agent can still invoke it directly).
    """
    started = time.monotonic()
    if runner not in ACCEPT_RUNNERS:
        return 126, time.monotonic() - started, False, f"[planctl] unknown accept runner: {runner!r}"
    argv: list[str] | None = None
    if runner == "whitelist":
        argv, blocked = _accept_argv(cmd)
        if argv is None:
            return 126, time.monotonic() - started, False, f"[planctl] accept runner blocked: {blocked}"
    basetemp = f".pytest-tmp-planctl-{os.getpid()}-{time.monotonic_ns()}"
    # Pre-clean the path the command names for itself, BEFORE launching it.
    # pytest wipes basetemp on entry, and that wipe goes through the host's
    # delete guard: when a dozen accepts wipe their leftovers concurrently the
    # guard's trash operation is aborted by Windows ("Some operations were
    # aborted") and fails closed, so every test in that command errors at
    # setup. Doing the wipe here, sequentially in the caller's thread, keeps
    # pytest's own wipe a no-op -- nothing left to delete, nothing to abort.
    explicit = _explicit_basetemp(cmd)
    if explicit and not _same_path(explicit, basetemp):
        _rmtree_quietly(root / explicit)
    try:
        proc = subprocess.run(
            cmd if runner == "shell" else argv,
            shell=runner == "shell",
            cwd=str(root), capture_output=True, text=True,
            timeout=timeout, env=_accept_env(basetemp), errors="replace",
        )
        return proc.returncode, time.monotonic() - started, False, (proc.stdout or "") + (proc.stderr or "")
    except subprocess.TimeoutExpired as exc:
        partial = exc.stdout if isinstance(exc.stdout, str) else ""
        partial += (exc.stderr if isinstance(exc.stderr, str) else "")
        return 124, time.monotonic() - started, True, partial + f"\n[planctl] timed out after {timeout:g}s"
    except OSError as exc:
        return 127, time.monotonic() - started, False, f"[planctl] could not start the command: {exc}"
    finally:
        # pytest leaves its basetemp tree behind, and this directory belongs to
        # exactly one command. The command's own --basetemp is cleaned too, so
        # the next run's session-start wipe has nothing to do. ignore_errors
        # because a released handle on Windows can still be closing -- a
        # leftover directory is harmless, a crash in a cleanup path is not.
        _rmtree_quietly(root / basetemp)
        if explicit and not _same_path(explicit, basetemp):
            _rmtree_quietly(root / explicit)

def accept_ok(run: AcceptRun) -> bool:
    if not run.ran or run.timed_out:
        return False
    expect = (run.expect or "rc0").strip()
    if expect.startswith("stdout~"):
        pattern = expect[len("stdout~"):].strip().strip("'\"")
        return run.rc == 0 and pattern in run.output
    if expect in {"rc!=0", "rcnz"}:
        return run.rc != 0
    return run.rc == 0

def describe_run(run: AcceptRun) -> str:
    if not run.ran:
        return run.note or "not run"
    if run.timed_out:
        limit = f" (limit {run.budget:g}s)" if run.budget else ""
        return f"timed out after {run.seconds:.1f}s{limit}"
    headline = ""
    for line in reversed(run.output.strip().splitlines()):
        if line.strip():
            headline = line.strip()[:120]
            break
    return f"rc={run.rc}" + (f" ({headline})" if headline else "")

def witness_digests(root: Path, paths: list[str]) -> dict[str, str]:
    """Content digests of the files that *are* the assertion.

    E14 hashing the `cmd` text alone is not enough: the usual way to widen an
    assertion is to leave the command alone and edit the test file it names.
    Those files are the witness, so they get frozen too.
    """
    out: dict[str, str] = {}
    for rel in sorted(set(paths)):
        target = root / rel
        try:
            out[rel] = sha(target.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
    return out

def _scope_files(item: SpecItem) -> list[str]:
    files: list[str] = []
    for reference in item.scope:
        path_text, _ = spec_reference(reference)
        if path_text and path_text not in files:
            files.append(path_text)
    return files

def _looks_like_pytest(cmd: str) -> bool:
    head = cmd.strip().split()
    if not head:
        return False
    if Path(head[0].replace("\\", "/")).name in {"pytest", "py.test"}:
        return True
    return re.search(r"(^|[\s;&|])(pytest|py\.test)(\s|$)", cmd) is not None

def _probe_command(cmd: str) -> str:
    """Build the collect-only probe without colliding with the real run.

    pytest *empties* its `--basetemp` directory at session start. Reusing the
    accept command's directory for the probe therefore deletes the tree the
    real run is still using, which surfaces as a single session error in an
    otherwise green suite -- intermittent, and very hard to attribute. The
    probe gets its own directory next to it.
    """
    match = re.search(r"--basetemp(?:=|\s+)(\S+)", cmd)
    if match:
        base = match.group(1)
        cmd = (cmd[:match.start()] + cmd[match.end():]).strip()
        return " ".join(f"{cmd} --basetemp={base}-collect --collect-only -q --rootdir=.".split())
    return f"{cmd} --collect-only -q --rootdir=."


def _pytest_collected(root: Path, cmd: str, timeout: float,
                      runner: str = ACCEPT_RUNNER_DEFAULT) -> list[str]:
    """Ask pytest which files it would import -- the only honest coverage signal.

    Two output shapes have to be handled, because appending `--collect-only -q`
    to a command that already carries `-q` puts pytest in its summary mode:
        tests/test_x.py::test_a          (node id)
        tests/test_x.py: 3               (file and count)
    Paths are relative to pytest's rootdir, which is not necessarily the
    project root, so matching against the scope is done on path suffixes.
    """
    rc, _, timed_out, output = run_accept(root, _probe_command(cmd), timeout, runner)
    if timed_out:
        return []
    files: list[str] = []
    for line in output.splitlines():
        line = line.strip()
        if not line or line.startswith("<") or line.startswith("="):
            continue
        candidate = ""
        if "::" in line:
            candidate = line.split("::", 1)[0].strip()
        else:
            match = re.match(r"^(.*?\.py):\s*\d+$", line)
            if match:
                candidate = match.group(1).strip()
        if not candidate:
            continue
        candidate = candidate.replace("\\", "/")
        while candidate.startswith("./"):
            candidate = candidate[2:]
        files.append(candidate)
    return sorted(set(files))

def _same_path(scope: str, collected: str) -> bool:
    left = scope.replace("\\", "/").strip().lstrip("./")
    right = collected.replace("\\", "/").strip()
    while right.startswith("./"):
        right = right[2:]
    if not left or not right:
        return False
    return right == left or right.endswith("/" + left)

def _scope_hit(root: Path, item: SpecItem, cmd: str, timeout: float,
               runner: str = ACCEPT_RUNNER_DEFAULT) -> tuple[list[str], str, list[str]]:
    """Which scope files this command actually reads, and what it read at all.

    Literal path in the command is accepted as evidence; otherwise a pytest
    command is asked to collect, and its collected files are intersected with
    the scope. Anything else is "unknown", which is reported as unknown.
    """
    files = _scope_files(item)
    if not files:
        return [], "none", []
    normalized = cmd.replace("\\", "/")
    literal = [name for name in files if name in normalized]
    if literal:
        return literal, "literal", []
    if _looks_like_pytest(cmd):
        collected = _pytest_collected(root, cmd, min(timeout, 60), runner)
        hit = [name for name in files if any(_same_path(name, other) for other in collected)]
        if hit:
            return hit, "collect", collected
        return [], "none", collected
    return [], "none", []

def _run_one(root: Path, item: SpecItem, entry: dict, timeout: float,
             runner: str = ACCEPT_RUNNER_DEFAULT) -> AcceptRun:
    accept_id = str(entry.get("id", "") or "A?")
    cmd = str(entry.get("cmd", "") or "").strip()
    run = AcceptRun(item=item.id, accept=accept_id, cmd=cmd, expect=str(entry.get("expect", "") or "rc0"))
    if not cmd:
        run.note = "accept has no cmd"
        return run
    run.ran = True
    run.budget = timeout
    run.rc, run.seconds, run.timed_out, run.output = run_accept(root, cmd, timeout, runner)
    if not accept_ok(run):
        run.tail = output_tail(run.output)
    run.touched, run.hit, run.collected = _scope_hit(root, item, cmd, timeout, runner)
    if run.collected:
        # The assertion is the test file, not the scope. Freeze the former.
        scope = set(_scope_files(item))
        run.witnesses = witness_digests(root, [name for name in run.collected if name not in scope])
    return run

def collect_evidence(root: Path, items: list[SpecItem], timeout: float = ACCEPT_TIMEOUT,
                     jobs: int = ACCEPT_JOBS, execute: bool = True,
                     skipped: dict[str, str] | None = None,
                     runner: str = ACCEPT_RUNNER_DEFAULT) -> list[ItemEvidence]:
    """Turn items into evidence. Order is preserved; execution is concurrent."""
    evidence = [ItemEvidence(item=item) for item in items]
    skip_reasons = skipped or {}
    tasks: list[tuple[int, dict]] = []
    for index, entry in enumerate(evidence):
        item = entry.item
        if item.id in skip_reasons:
            entry.state = "skipped"
            entry.reason = skip_reasons[item.id]
            continue
        if item.status != "active":
            entry.state = "unverified"
            entry.reason = f"status is {item.status or 'unset'}; only active items are enforced"
            continue
        if item.owner != "human":
            entry.state = "pending-approval"
            entry.reason = "owner is agent: the accept must be reviewed by a human before it is enforced"
            continue
        if not item.accept:
            entry.state = "unverified"
            entry.reason = "no accept command"
            continue
        if not execute:
            entry.state = "unverified"
            entry.reason = "accept not executed (L1/L2 only)"
            continue
        for accept_entry in item.accept:
            tasks.append((index, accept_entry))

    if tasks:
        # Sequentially remove what the last run left behind at every named
        # basetemp, before any command starts. Concurrent wipes of leftovers
        # are what trips the host delete guard; here each removal runs alone,
        # and pytest's own entry wipe then has nothing to delete.
        for _, entry in tasks:
            name = _explicit_basetemp(str(entry.get("cmd", "") or "").strip())
            if name:
                _rmtree_quietly(root / name)
        workers = max(1, min(jobs, len(tasks)))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [(index, pool.submit(_run_one, root, evidence[index].item, entry, timeout, runner))
                       for index, entry in tasks]
            for index, future in futures:
                try:
                    evidence[index].runs.append(future.result())
                except Exception as exc:  # a crash in one accept must not lose the rest
                    evidence[index].runs.append(AcceptRun(
                        item=evidence[index].item.id, accept="?", cmd="", note=f"runner crashed: {exc}",
                    ))

    for entry in evidence:
        entry.witnesses = {}
        for run in entry.runs:
            entry.witnesses.update(run.witnesses)
        if entry.state in {"pending-approval"} or not entry.runs:
            continue
        failures = [run for run in entry.runs if not accept_ok(run)]
        if failures:
            entry.state = "failed"
            entry.reason = describe_run(failures[0])
            continue
        touched = sorted({name for run in entry.runs for name in run.touched})
        if touched:
            entry.state = "verified"
            entry.reason = "accept read " + ", ".join(touched)
        else:
            entry.state = "unverified"
            entry.reason = "no accept command touched a file in scope, so a green result proves nothing"
    return evidence

def _frozen_coverage(root: Path, items: list[SpecItem], report: Report | None,
                     frozen_out: dict[str, dict]) -> dict[str, str]:
    """E14: compare each active item's accept digest with the frozen value."""
    states: dict[str, str] = {}
    by_doc: dict[str, list[SpecItem]] = {}
    for item in items:
        by_doc.setdefault(item.doc, []).append(item)

    for doc_rel, group in sorted(by_doc.items()):
        topic = spec_topic(doc_rel)
        lock = load_lock(root, topic)
        active = [item for item in group if item.status == "active"]
        if lock is None:
            if active and report is not None:
                report.add(WARN, "E14", doc_rel,
                           f"{len(active)} active item(s) are not frozen; run `planctl freeze --topic {topic}`")
            for item in group:
                states[item.id] = "no-lock"
            continue
        frozen_items = lock.get("items") if isinstance(lock.get("items"), dict) else {}
        frozen_witnesses = lock.get("witnesses") if isinstance(lock.get("witnesses"), dict) else {}
        for item in group:
            frozen = frozen_items.get(item.id) if isinstance(frozen_items, dict) else None
            if not isinstance(frozen, dict):
                states[item.id] = "unfrozen"
                if item.status == "active" and report is not None:
                    report.add(WARN, "E14", item.where(),
                               f"{item.id} is active but absent from {topic}{LOCK_SUFFIX}; "
                               f"run `planctl freeze --topic {topic}`")
                continue
            record = dict(frozen)
            record["witnesses"] = frozen_witnesses.get(item.id) if isinstance(frozen_witnesses.get(item.id), dict) else {}
            frozen_out[item.id] = record
            current = item_snapshot(root, item)
            if item.status != "active":
                states[item.id] = "frozen"
                continue
            if str(frozen.get("accept_digest", "")) != current["accept_digest"]:
                states[item.id] = "changed"
                if report is not None:
                    detail = _accept_diff(frozen.get("accept", []), current["accept"])
                    report.add(ERR, "E14", item.where(),
                               f"{item.id}: accept differs from the frozen value ({detail}); "
                               f"a human must re-freeze with `planctl freeze --topic {topic}`")
            else:
                states[item.id] = "frozen"
    return states

def _accept_diff(frozen: list, current: list) -> str:
    def index_of(entries: object) -> dict[str, str]:
        out: dict[str, str] = {}
        if isinstance(entries, list):
            for entry in entries:
                if isinstance(entry, dict):
                    out[str(entry.get("id", ""))] = canonical(entry)
        return out

    old, new = index_of(frozen), index_of(current)
    added = sorted(set(new) - set(old))
    removed = sorted(set(old) - set(new))
    changed = sorted(key for key in set(old) & set(new) if old[key] != new[key])
    parts: list[str] = []
    if added:
        parts.append("added " + ", ".join(added))
    if removed:
        parts.append("removed " + ", ".join(removed))
    if changed:
        parts.append("changed " + ", ".join(changed))
    return "; ".join(parts) or "digest mismatch"

def _check_witnesses(root: Path, bundle: EvidenceBundle, report: Report) -> None:
    """E14, second half: the assertion files themselves must not drift.

    Only pytest-derived witnesses exist. For everything else the honest answer
    is "no witness was recorded", which the lock simply does not claim.
    """
    for entry in bundle.evidence:
        if entry.item.status != "active":
            continue
        record = bundle.frozen.get(entry.item.id) or {}
        expected = record.get("witnesses") if isinstance(record, dict) else None
        if not isinstance(expected, dict) or not expected:
            continue
        for path, digest in sorted(expected.items()):
            current = entry.witnesses.get(path)
            if current is None:
                report.add(ERR, "E14", entry.item.where(),
                           f"{entry.item.id}: assertion file {path} is no longer collected by its accept; "
                           f"the check was narrowed or removed")
            elif current != digest:
                report.add(ERR, "E14", entry.item.where(),
                           f"{entry.item.id}: assertion file {path} changed since freeze "
                           f"(the assertion, not the code); a human must re-freeze")

def scope_line_count(root: Path) -> int:
    """Code lines under the current active scope -- the denominator of blast_ratio."""
    total = 0
    for item in load_spec_items(root):
        if item.status != "active":
            continue
        for reference in item.scope:
            path_text, symbol = spec_reference(reference)
            target = root / path_text
            if not target.is_file():
                continue
            span = symbol_span(target, symbol) if symbol else None
            if span:
                total += max(0, span[1] - span[0] + 1)
            else:
                try:
                    total += sum(1 for _ in target.open("r", encoding="utf-8", errors="replace"))
                except OSError:
                    continue
    return total

def git_delta_loc(root: Path) -> int | None:
    """Code changes (staged, unstaged and untracked) in lines.

    Use the exact change set that feeds E18: prose and generated reports are
    excluded, otherwise REVIEW.md would report one ΔLOC in section 4 and a
    different one in section 7 for the same turn. None means git could not
    produce complete evidence; it must never be read as zero.
    """
    changes, ok = collect_changes(root)
    if not ok:
        return None
    return sum(change.added + change.removed for change in changes if is_code_path(change.path))

def _check_lock_tamper(root: Path, report: Report, since: str = "HEAD") -> None:
    """E14, third half: a lock rewritten on its own is not a freeze, it is a bypass.

    Re-freezing is legitimate only *after* the spec changed. A lock that moves
    while its spec stands still means the acceptance truth was edited in place --
    the one move that would otherwise satisfy E14 by agreeing with itself.
    """
    changes, ok = collect_changes(root, since)
    if not ok:
        return
    touched = {change.path for change in changes}
    for path in sorted(touched):
        if not path.endswith(LOCK_SUFFIX):
            continue
        topic = Path(path).name[: -len(LOCK_SUFFIX)]
        spec_rel = f"{SPECS}/{topic}.md"
        if spec_rel in touched:
            continue
        report.add(ERR, "E14", path,
                   f"{path} 被直接改写，而 {spec_rel} 本轮没有任何变化；"
                   f"冻结值只能在规格变化之后由人执行 `planctl freeze` 更新")

def run_native_tests(root: Path, report: Report, cmd: str, timeout: float,
                     runner: str = ACCEPT_RUNNER_DEFAULT) -> dict[str, object]:
    """E16, second half: the tests that existed before the task is the oracle.

    They cannot be widened by the turn under review, which is precisely why they
    are worth running. This is opt-in because planctl cannot know how a project
    runs its own suite, and guessing would be a lie dressed as a check.
    """
    rc, seconds, timed_out, output = run_accept(root, cmd, timeout, runner)
    headline = ""
    for line in reversed(output.strip().splitlines()):
        if line.strip():
            headline = line.strip()[:160]
            break
    ok = rc == 0 and not timed_out
    if not ok:
        report.add(ERR, "E16", "native tests",
                   f"`{cmd}` 失败（{'timeout' if timed_out else f'rc={rc}'}）；"
                   f"项目原有测试是独立 oracle，它红了就说明这次改动破坏了别处。{headline}")
    return {"cmd": cmd, "rc": rc, "seconds": round(seconds, 1), "ok": ok, "headline": headline}

def check_evidence(root: Path, report: Report, execute: bool = True,
                   timeout: float = ACCEPT_TIMEOUT, jobs: int = ACCEPT_JOBS,
                   changed: set[str] | None = None,
                   native_tests: str = "",
                   skipped: dict[str, str] | None = None,
                   runner: str = ACCEPT_RUNNER_DEFAULT) -> EvidenceBundle:
    """E12 / E13 / E14 over the whole docs/specs tree."""
    bundle = EvidenceBundle()
    if not (root / SPECS).is_dir():
        return bundle

    items = load_spec_items(root)
    if not items:
        return bundle

    states = _frozen_coverage(root, items, report, bundle.frozen)
    bundle.evidence = collect_evidence(root, items, timeout=timeout, jobs=jobs,
                                       execute=execute, skipped=skipped, runner=runner)
    _check_witnesses(root, bundle, report)

    for entry in bundle.evidence:
        item = entry.item
        entry.frozen_state = states.get(item.id, "")
        if entry.state == "failed":
            # A failure in an item that did not change this turn is a regression,
            # not a spec/code mismatch: something else broke it. E16 is the fence
            # that lets a human say "the rest still works" and mean it.
            regressed = changed is not None and item.id not in changed
            for run in entry.runs:
                if accept_ok(run):
                    continue
                if regressed:
                    report.add(ERR, "E16", item.where(),
                               f"{item.id}/{run.accept}: 本轮没有变更这条条目，它的 accept 却失败了"
                               f"（{describe_run(run)}）——回退，或补一条 exec 变更")
                else:
                    report.add(ERR, "E12", item.where(),
                               f"{item.id}/{run.accept}: {describe_run(run)} -- {run.cmd}")
        elif entry.state == "unverified" and item.status == "active":
            if not item.accept:
                report.add(WARN, "E13", item.where(), f"{item.id}: no accept command; item stays unverified")
            elif entry.runs and item.owner == "human":
                report.add(WARN, "E13", item.where(), f"{item.id}: {entry.reason}")

    active = [item for item in items if item.status == "active"]
    counts = {"verified": 0, "failed": 0, "unverified": 0, "pending-approval": 0, "skipped": 0}
    for entry in bundle.evidence:
        if entry.item.status == "active":
            counts[entry.state] = counts.get(entry.state, 0) + 1
    delta_loc = git_delta_loc(root)
    lines = scope_line_count(root)
    unverified = counts["unverified"] + counts["pending-approval"]
    bundle.numbers = {
        "items": len(items),
        "active": len(active),
        **counts,
        "unverified_ratio": round(unverified / len(active), 3) if active else 0.0,
        "delta_loc": delta_loc,
        "scope_lines": lines,
        "blast_ratio": round(delta_loc / lines, 3) if (delta_loc and lines) else None,
    }
    _check_lock_tamper(root, report)
    if native_tests:
        bundle.numbers["native_tests"] = run_native_tests(root, report, native_tests, timeout, runner)
    return bundle


# --------------------------------------------------------------- accepted gate
#
# REVIEW.md is for one reading. Acceptance needs something a later process can
# consume without re-running the whole evidence layer: a snapshot that binds the
# verdict to the exact specs and scoped code it was produced from. The snapshot
# is deliberately not a human signature -- it only says "this evidence still
# describes the current tree", and goes stale the moment either side moves.

def _digest_files(entries: list[tuple[str, bytes | None]]) -> str:
    digest = hashlib.sha256()
    for rel, data in sorted(entries):
        digest.update(rel.encode("utf-8"))
        digest.update(b"\0")
        digest.update(b"MISSING" if data is None else data)
        digest.update(b"\0")
    return "sha256:" + digest.hexdigest()


def spec_content_digest(root: Path) -> str:
    """Digest every spec and lock file, independent of git state."""
    base = root / SPECS
    entries: list[tuple[str, bytes | None]] = []
    if base.is_dir():
        for path in sorted(base.rglob("*")):
            if not path.is_file() or any(part in SKIP_DIRS for part in path.parts):
                continue
            rel = path.relative_to(root).as_posix()
            try:
                entries.append((rel, path.read_bytes()))
            except OSError:
                entries.append((rel, None))
    return _digest_files(entries)


def scope_content_digest(root: Path) -> str:
    """Digest the current contents of every active item's scope file.

    Whole files, not symbol slices: a changed line elsewhere in the same file
    is still a reviewable change, and E11 decides whether it was authorized.
    Committing after review must not invalidate the evidence, so this does not
    use `git diff`.
    """
    references: set[str] = set()
    for item in load_spec_items(root):
        if item.status != "active":
            continue
        for reference in item.scope:
            path_text, _ = spec_reference(reference)
            if path_text:
                references.add(_normalize_path(path_text))
    entries: list[tuple[str, bytes | None]] = []
    for rel in sorted(references):
        path = root / rel
        try:
            entries.append((rel, path.read_bytes() if path.is_file() else None))
        except OSError:
            entries.append((rel, None))
    return _digest_files(entries)


def change_set_digest(change_set: ChangeSet) -> str:
    """Audit-only digest of the review-time *code* change set.

    Exclude generated reports and the local evidence file itself. Otherwise the
    second review of an unchanged tree would hash the first review's artifacts.
    """
    payload = []
    for change in change_set.code_changes():
        payload.append({
            "path": change.path,
            "status": change.status,
            "added": change.added,
            "removed": change.removed,
            "old_path": change.old_path,
            "binary": change.binary,
            "hunks": [[hunk.start, hunk.count, hunk.added, hunk.removed] for hunk in change.hunks],
        })
    return sha(canonical(payload))


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def _ensure_evidence_ignored(path: Path) -> None:
    """Keep local evidence out of git when review runs without install-hooks."""
    ignore = path.parent / ".gitignore"
    local_names = (EVIDENCE_NAME, HOOK_CONFIG_NAME)
    try:
        if ignore.is_file():
            text = ignore.read_text(encoding="utf-8")
            present = {line.strip() for line in text.splitlines()}
            missing = [name for name in local_names if name not in present]
            if not missing:
                return
            if text and not text.endswith("\n"):
                text += "\n"
            ignore.write_text(text + "\n".join(missing) + "\n", encoding="utf-8")
        else:
            ignore.write_text(
                "sessions/\nOPEN.md\nheartbeat.log\n" + "\n".join(local_names) + "\n",
                encoding="utf-8",
            )
    except OSError:
        # An unwritable ignore file must not hide the evidence itself; the
        # repository's own ignore rules may already cover .planctl-hook/.
        pass


def evidence_document(root: Path, bundle: EvidenceBundle, report: Report,
                      change_set: ChangeSet) -> dict[str, object]:
    """Build the v1 snapshot; `accepted` is computed, never passed in."""
    active = [item for item in load_spec_items(root) if item.status == "active"]
    items: dict[str, dict[str, str]] = {}
    for entry in bundle.evidence:
        if entry.item.status != "active":
            continue
        record: dict[str, object] = {
            "state": entry.state,
            "frozen_state": entry.frozen_state,
            "reason": entry.reason,
        }
        tails = [{"accept": run.accept, "tail": run.tail}
                 for run in entry.runs if not accept_ok(run) and run.tail]
        if tails:
            # Only failures carry text, so a green review writes nothing extra
            # and the snapshot's size stays independent of output volume.
            record["tails"] = tails
        items[entry.item.id] = record

    errors = [finding.as_dict() for finding in report.findings if finding.level == ERR]
    reasons: list[str] = []
    if not active:
        reasons.append("no active spec items")
    missing = [item.id for item in active if item.id not in items]
    if missing:
        reasons.append("missing evidence for " + ", ".join(missing[:3]))
    for item in active:
        entry = items.get(item.id)
        if entry and entry["state"] != "verified":
            reasons.append(f"{item.id} is {entry['state']}")
        if entry and entry["frozen_state"] != "frozen":
            reasons.append(f"{item.id} is {entry['frozen_state']}")
    if errors:
        reasons.append(f"{len(errors)} error(s) in evidence")
    if not change_set.git_ok:
        reasons.append("change set was not evaluated")
    if not change_set.frozen:
        reasons.append("specs are not frozen")
    native = bundle.numbers.get("native_tests") if isinstance(bundle.numbers, dict) else None
    if isinstance(native, dict) and not native.get("ok"):
        reasons.append("native tests failed")

    git_code, git_head = git_output(root, "rev-parse", "HEAD")
    return {
        "version": 1,
        "kind": "planctl-evidence",
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "git_head": git_head.strip() if git_code == 0 else "",
        "spec_digest": spec_content_digest(root),
        "scope_digest": scope_content_digest(root),
        "diff_digest": change_set_digest(change_set),
        "change_set": {
            "git_ok": change_set.git_ok,
            "frozen": change_set.frozen,
            "exec_items": sorted(change_set.exec_items),
            "textual_items": sorted(change_set.textual_items),
            "unsupported_items": sorted(change_set.unsupported_items),
        },
        "items": items,
        "errors": errors,
        "findings": [finding.as_dict() for finding in report.findings],
        "numbers": bundle.numbers,
        "native_tests": native if isinstance(native, dict) else None,
        "accepted": not reasons,
        "reason": "；".join(reasons),
    }


def write_evidence(root: Path, bundle: EvidenceBundle, report: Report,
                   change_set: ChangeSet) -> dict[str, object]:
    data = evidence_document(root, bundle, report, change_set)
    path = _hook_path(root) / EVIDENCE_NAME
    _ensure_evidence_ignored(path)
    _atomic_write(path, json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return data


def _load_evidence(path: Path) -> dict[str, object] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def accepted_problems(root: Path) -> list[str]:
    """Why the current tree is not covered by fresh accepted evidence."""
    if not (root / SPECS).is_dir():
        return []
    path = _hook_path(root) / EVIDENCE_NAME
    if not path.is_file():
        return ["no evidence snapshot; run `planctl review`"]
    data = _load_evidence(path)
    if data is None:
        return ["evidence.json is not a readable JSON object"]
    if data.get("version") != 1 or data.get("kind") != "planctl-evidence":
        return ["evidence.json has an unknown version or kind"]

    problems: list[str] = []
    if data.get("spec_digest") != spec_content_digest(root):
        problems.append("specs or locks changed since review")
    if data.get("scope_digest") != scope_content_digest(root):
        problems.append("scoped code changed since review")

    change = data.get("change_set")
    if not isinstance(change, dict) or not change.get("git_ok"):
        problems.append("review did not evaluate a git change set")
    elif not change.get("frozen"):
        problems.append("review ran before the specs were frozen")

    errors = data.get("errors")
    if not isinstance(errors, list) or errors:
        problems.append("review recorded errors")

    active = [item for item in load_spec_items(root) if item.status == "active"]
    if not active:
        problems.append("no active spec items")
    items = data.get("items")
    if not isinstance(items, dict):
        items = {}
    missing = [item.id for item in active if item.id not in items]
    if missing:
        problems.append("missing item evidence: " + ", ".join(missing[:3]))
    for item in active:
        entry = items.get(item.id)
        if not isinstance(entry, dict):
            continue
        if entry.get("state") != "verified":
            problems.append(f"{item.id} is {entry.get('state', 'unknown')}")
        if entry.get("frozen_state") != "frozen":
            problems.append(f"{item.id} is {entry.get('frozen_state', 'unknown')}")

    native = data.get("native_tests")
    if isinstance(native, dict) and not native.get("ok"):
        problems.append("native tests failed")
    if data.get("accepted") is not True:
        problems.append("evidence is marked not accepted")
    return problems


def check_accepted(root: Path, report: Report) -> None:
    """E19: consume a fresh snapshot; never execute accepts here."""
    if not (root / SPECS).is_dir():
        return
    problems = accepted_problems(root)
    if not problems:
        return
    report.add(
        ERR, "E19", f"{HOOK_DIR}/{EVIDENCE_NAME}",
        "accepted 证据不成立：" + "；".join(problems[:8])
        + "。运行 `planctl review` 重新生成，不要手写 evidence.json",
    )


# ---------------------------------------------------------------- change rules
#
# The classification below is the whole design in one function: only a change to
# what an accept *decides*, or to which code an item *owns*, can ask for code to
# move. A prose edit changes nothing executable, so it cannot justify touching
# code -- and saying so is a machine decision, not a matter of taste.

@dataclass
class ItemState:
    """One item reduced to the five things a change can consist of."""
    status: str = ""
    owner: str = ""
    scope: list[str] = field(default_factory=list)
    accept: list[dict] = field(default_factory=list)
    body_digest: str = ""
    textual: bool = False
    item: SpecItem | None = None

def _state_of_item(item: SpecItem) -> ItemState:
    return ItemState(
        status=item.status,
        owner=item.owner,
        scope=list(item.scope),
        accept=accept_canonical(item.accept),
        # Prose is normalised before hashing: reflowing a paragraph is not a change.
        body_digest=sha(" ".join(item.body.split())),
        textual=item.textual,
        item=item,
    )

def _state_of_lock(entry: dict, item: SpecItem | None) -> ItemState:
    accept = entry.get("accept")
    return ItemState(
        status=str(entry.get("status", "")),
        owner=str(entry.get("owner", "")),
        scope=[str(value) for value in (entry.get("scope") or [])],
        accept=[value for value in accept if isinstance(value, dict)] if isinstance(accept, list) else [],
        body_digest=str(entry.get("body_digest", "")),
        textual=bool(item.textual) if item is not None else False,
        item=item,
    )

def _compare_states(old: ItemState, new: ItemState) -> tuple[list[str], list[str], bool]:
    labels: list[str] = []
    details: list[str] = []
    if canonical(old.accept) != canonical(new.accept):
        labels.append("accept")
        details.append(f"accept 变化（{_accept_diff(old.accept, new.accept)}）")
    if old.scope != new.scope:
        labels.append("scope")
        added = [ref for ref in new.scope if ref not in old.scope]
        dropped = [ref for ref in old.scope if ref not in new.scope]
        detail = "scope 变化"
        if added:
            detail += f"：+{', '.join(added)}"
        if dropped:
            detail += f"：-{', '.join(dropped)}"
        details.append(detail)
    if old.status != new.status:
        labels.append("status")
        details.append(f"status {old.status or '-'} → {new.status or '-'}")
    if old.owner != new.owner:
        labels.append("owner")
        details.append(f"owner {old.owner or '-'} → {new.owner or '-'}")
    return labels, details, old.body_digest != new.body_digest

def classify_items(root: Path, since: str = "HEAD") -> dict[str, dict[str, object]]:
    """Classify every spec item against the *committed* spec.

    exec        -- accept, scope or status changed; this is what justifies code
    textual     -- prose changed, accept unchanged, declared `textual: true`
    unsupported -- prose changed, accept unchanged, not declared: the item lost
                   its executable meaning, which is an error, not a warning
    inactive    -- draft or retired, i.e. not currently binding
    unfrozen    -- nothing to compare against, so nothing can be claimed

    The baseline is the commit, not the lock, and that distinction is the whole
    point. A human re-freezes *after* editing the accept, so a lock-based
    baseline would find "no change" at exactly the moment the gate needs to see
    one, and the turn would look like unrequested code movement. The lock is the
    baseline for E14 ("is this the assertion we agreed to"); the commit is the
    baseline for E11/E15 ("what did this turn ask for").

    The lock is still used as a fallback when git is unavailable, which keeps the
    classification useful in an export without history -- just less sharp.
    """
    out: dict[str, dict[str, object]] = {}
    changes, git_ok = collect_changes(root, since)

    for doc in iter_spec_docs(root):
        topic = spec_topic(doc.rel)
        current = {item.id: item for item in parse_spec_doc(doc)}
        current_states = {spec_id: _state_of_item(item) for spec_id, item in current.items()}
        baseline: dict[str, ItemState] = {}
        baseline_items: dict[str, SpecItem] = {}
        known = False

        if git_ok:
            source = ref_source(root, since, doc.rel)
            known = True
            if source is not None:
                baseline_items = {item.id: item
                                  for item in parse_spec_items_text(source, doc.rel)}
                baseline = {spec_id: _state_of_item(item)
                            for spec_id, item in baseline_items.items()}
        else:
            lock = load_lock(root, topic)
            frozen = lock.get("items") if isinstance(lock, dict) else None
            if isinstance(frozen, dict):
                known = True
                baseline = {spec_id: _state_of_lock(entry, current.get(spec_id))
                            for spec_id, entry in frozen.items() if isinstance(entry, dict)}

        def record(spec_id: str, kind: str, labels: list[str], detail: str,
                   item: SpecItem | None,
                   prose: tuple[str, str] | None = None) -> None:
            out[spec_id] = {
                "doc": doc.rel, "topic": topic, "kind": kind, "labels": labels,
                "detail": detail, "item": item,
                "status": item.status if item is not None else "removed",
            }
            if prose is not None:
                # Carried so `delta` can put the two paragraphs side by side.
                # Without it the agent (and the reviewer) only sees "正文变化",
                # which is a pointer, not a task.
                out[spec_id]["old_body"] = prose[0]
                out[spec_id]["new_body"] = prose[1]

        if not known:
            for spec_id, item in current.items():
                kind = "unfrozen" if item.status == "active" else "draft"
                record(spec_id, kind, ["未冻结"],
                       f"{doc.rel} 无 git 基线也无 lock 文件，无法计算条目级 diff", item)
            continue

        for spec_id in sorted(set(baseline) | set(current)):
            item = current.get(spec_id)
            if item is None:
                record(spec_id, "exec", ["删除"], f"条目已从 {doc.rel} 移除", None)
                continue
            if spec_id not in baseline:
                kind = "exec" if item.status == "active" else "draft"
                record(spec_id, kind, ["新增"], "基线里没有这条条目（新增或此前未生效）", item)
                continue
            labels, details, prose = _compare_states(baseline[spec_id], current_states[spec_id])
            pair: tuple[str, str] | None = None
            if prose:
                old_item = baseline_items.get(spec_id)
                pair = (old_item.body if old_item is not None else "", item.body)
            if labels:
                kind = "exec" if item.status in {"active", "retired"} else "inactive"
                record(spec_id, kind, labels, "；".join(details) + " ⇒ exec", item, pair)
            elif prose:
                if item.textual:
                    record(spec_id, "textual", ["正文"],
                           "正文变化但 accept 未变（已标 textual），零代码改动", item, pair)
                else:
                    record(spec_id, "unsupported", ["正文"],
                           "正文变化但 accept 未变、未标 textual —— 机器无法判断代码该不该动", item, pair)
            else:
                record(spec_id, "unchanged", [], "", item)
    return out

def public_symbol_table(source: str) -> dict[str, str]:
    """Top-level exported definitions and their signatures (E17's whole input).

    Underscore names are private by convention, and a nested definition is not
    importable from outside, so neither is part of the contract this checks.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return {}
    table: dict[str, str] = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name.startswith("_"):
                continue
            table[node.name] = _signature_of(node) or f"def {node.name}(?)"
        elif isinstance(node, ast.ClassDef):
            if node.name.startswith("_"):
                continue
            try:
                bases = ", ".join(ast.unparse(base) for base in node.bases)
            except Exception:
                bases = "?"
            table[node.name] = f"class {node.name}({bases})"
    return table

def _signature_of(node: ast.AST) -> str:
    try:
        args = ast.unparse(node.args)  # type: ignore[attr-defined]
        ret = f" -> {ast.unparse(node.returns)}" if getattr(node, "returns", None) else ""
    except Exception:
        return ""
    return f"def {getattr(node, 'name', '?')}({args}){ret}"

def _span_covered(span: tuple[int, int] | None, allowed: list[tuple[int, int]]) -> bool:
    if span is None:
        return False
    low, high = span
    # Intersection is not authorization: one in-scope line must not legitimize
    # the rest of a hunk that crosses into an adjacent, unowned symbol.
    return any(start <= low and high <= end for start, end in allowed)

def check_change_set(root: Path, report: Report, since: str = "HEAD",
                     loc_budget: int | None = None) -> ChangeSet:
    """E11 / E15 / E17 / E18: is this change set inside what the spec asked for?"""
    bundle = ChangeSet(since=since)
    if not (root / SPECS).is_dir():
        return bundle
    items = load_spec_items(root)
    if not any(item.status == "active" for item in items):
        return bundle

    classes = classify_items(root, since)
    for spec_id, info in sorted(classes.items()):
        kind = str(info.get("kind", ""))
        if kind == "exec":
            bundle.exec_items.append(spec_id)
        elif kind == "textual":
            bundle.textual_items.append(spec_id)
        elif kind == "unsupported":
            bundle.unsupported_items.append(spec_id)

    # Which files and line ranges a *changed* item is allowed to touch. An
    # unchanged item's scope is recorded separately: touching it is exactly the
    # "edited something nobody reviewed" case E11 exists for.
    for item in items:
        for reference in item.scope:
            path_text, symbol = spec_reference(reference)
            if not path_text:
                continue
            owners = bundle.declared_by.setdefault(path_text, [])
            if item.id not in owners:
                owners.append(item.id)
            if item.status != "active":
                continue
            if item.id not in bundle.exec_items:
                # Kept separately: a hunk landing here is the "someone else's
                # code" case, and the finding should name the owner.
                if not symbol:
                    bundle.other_spans.setdefault(path_text, []).append((1, 10 ** 9, item.id))
                else:
                    span = symbol_span(root / path_text, symbol)
                    if span is not None:
                        bundle.other_spans.setdefault(path_text, []).append((span[0], span[1], item.id))
                continue
            if not symbol:
                bundle.allowed_spans.setdefault(path_text, []).append((1, 10 ** 9))
                continue
            span = symbol_span(root / path_text, symbol)
            if span is not None:
                bundle.allowed_spans.setdefault(path_text, []).append(span)

    bundle.frozen = any(lock_path(root, spec_topic(doc.rel)).is_file() for doc in iter_spec_docs(root))

    changes, ok = collect_changes(root, since)
    bundle.git_ok = ok
    bundle.changes = changes
    code_changes = bundle.code_changes()
    bundle.delta_loc = sum(change.added + change.removed for change in code_changes)
    # B2: the budget is per changed item, and an item may declare its own.
    # Why the override exists: a deduplication or a rename legitimately moves
    # more lines than the change of meaning justifies, and the only honest place
    # to grant that room is the spec diff a human reviews -- not a CLI flag that
    # the hook would never pass.
    if loc_budget is not None:
        bundle.budget = loc_budget
    else:
        per_item = [
            item.budget if item.budget > 0 else LOC_PER_ITEM
            for item in items if item.id in bundle.exec_items
        ]
        bundle.budget = max(LOC_FLOOR, sum(per_item) if per_item else LOC_PER_ITEM)

    if not ok:
        report.add(WARN, "E11", f"git diff {since}",
                   "git could not produce a diff here, so E11/E15/E17/E18 were not evaluated")
        return bundle

    # E15, first half: prose changed with no executable consequence. The item is
    # now unenforceable, which is worse than being wrong, because nothing can
    # detect it later.
    for spec_id in bundle.unsupported_items:
        info = classes[spec_id]
        report.add(ERR, "E15", str(info.get("doc")),
                   f"{spec_id}: 正文变了但 accept 未变、也未标 `textual: true`；"
                   f"要么补一条能判定的 accept，要么显式声明这是纯措辞")

    if not bundle.frozen:
        if code_changes or bundle.exec_items:
            report.add(WARN, "E11", SPECS,
                       "规格尚未冻结，无从判断本轮改动是否越界；先运行 `planctl freeze --topic <t>`，"
                       "E11/E15/E17/E18 才会生效（此前的改动会被视为基线）")
        return bundle

    # E15, second half: code moved, but no item asked for it.
    if code_changes and not bundle.exec_items:
        names = ", ".join(sorted({change.path for change in code_changes})[:MAX_HUNKS_REPORTED])
        report.add(ERR, "E15", "change set",
                   f"{len(code_changes)} 个代码文件被改动（{names}），但没有任何条目变更它的 accept 或 scope；"
                   f"没让它改，它改了")

    _check_scope_bounds(root, bundle, report)
    _check_exports(root, bundle, classes, report)
    _check_budget(root, bundle, report)
    return bundle

def _is_mirror_of_allowed(root: Path, path: str,
                          allowed_spans: dict[str, list[tuple[int, int]]]) -> bool:
    """True when `path` was already a byte copy of a file the turn may touch.

    Both conditions are required: identical *before* the change (so this is a
    pre-existing vendored copy, not an unrelated file overwritten with an
    allowed one) and identical *after* (so the copy followed its source).
    """
    target = root / path
    try:
        current = target.read_bytes() if target.is_file() else b""
    except OSError:
        return False
    if not current:
        return False
    before = head_source(root, path)
    if before is None:
        return False
    for candidate in allowed_spans:
        if candidate == path:
            continue
        other = root / candidate
        try:
            if not other.is_file() or other.read_bytes() != current:
                continue
        except OSError:
            continue
        if head_source(root, candidate) == before:
            return True
    return False


def _check_scope_bounds(root: Path, bundle: ChangeSet, report: Report) -> None:
    """E11: every changed hunk must fall inside a changed item's scope."""
    for change in bundle.code_changes():
        path = change.path
        allowed = bundle.allowed_spans.get(path)
        if allowed is None:
            # A vendored copy of a file you were allowed to change is not a
            # second change: `install-hooks` keeps tools/planctl.py byte-identical
            # to planctl/planctl.py, so without this rule every edit to the tool
            # would demand that an unrelated item's scope be widened -- and the
            # obvious workaround (declaring the mirror twice) trips E10 instead.
            if _is_mirror_of_allowed(root, path, bundle.allowed_spans):
                continue
            owners = bundle.declared_by.get(path, [])
            guard = protected_reason(path)
            if guard:
                report.add(ERR, "E11", path,
                           f"{path} 是受保护区（{guard}），且没有任何变更条目把它的 scope 显式声明出来")
            elif owners:
                report.add(ERR, "E11", path,
                           f"{path} 由 {', '.join(owners)} 声明，但这些条目本轮没有 accept/scope 变更；"
                           f"改了没人审过的代码")
            else:
                report.add(ERR, "E11", path, f"{path} 不在任何 active 条目的 scope 内")
            continue

        full_file = any(start == 1 and end == 10 ** 9 for start, end in allowed)
        if change.status == "deleted":
            if not full_file:
                report.add(ERR, "E11", path,
                           f"{path} 被整文件删除，但没有变更条目以文件级 scope 声明它")
            continue
        if change.binary:
            if not full_file:
                report.add(ERR, "E11", path, f"{path} 是二进制文件且只被符号级 scope 声明")
            continue
        if not change.hunks:
            continue

        outside = [hunk for hunk in change.hunks if not _span_covered(hunk.span(), allowed)]
        if not outside:
            continue
        spots = ", ".join(hunk.label() for hunk in outside[:MAX_HUNKS_REPORTED])
        more = "" if len(outside) <= MAX_HUNKS_REPORTED else f" 等 {len(outside)} 处"
        # Naming the owner turns "you went out of scope" into "you edited
        # REQ-002's symbol", which is what a human needs to decide.
        landed: list[str] = []
        for hunk in outside:
            low, high = hunk.span()
            for start, end, owner in bundle.other_spans.get(path, []):
                if low <= end and high >= start and owner not in landed:
                    landed.append(owner)
        hint = f"；落在 {', '.join(landed)} 的符号上，但那条目本轮没有变更" if landed else ""
        report.add(ERR, "E11", f"{path}:{spots}",
                   f"{path}:{spots} 落在变更条目的 scope 之外{more}{hint}；"
                   f"scope 写窄了请走 `planctl expand`，不要自行扩大改动面")

def _check_exports(root: Path, bundle: ChangeSet, classes: dict[str, dict[str, object]],
                   report: Report) -> None:
    """E17: a public signature moved without any changed item claiming the symbol."""
    for change in bundle.code_changes():
        if not change.path.endswith(".py") or change.status in {"added", "deleted", "renamed"}:
            continue
        # Same reasoning as E11: a vendored copy cannot sign a contract twice.
        # If the source is in scope, the mirror inherits it.
        if change.path not in bundle.allowed_spans and _is_mirror_of_allowed(
                root, change.path, bundle.allowed_spans):
            continue
        old_source = head_source(root, change.path)
        if old_source is None:
            continue
        try:
            new_source = (root / change.path).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        old_table = public_symbol_table(old_source)
        new_table = public_symbol_table(new_source)
        allowed = bundle.allowed_spans.get(change.path, [])
        target = root / change.path
        for name in sorted(set(old_table) & set(new_table)):
            if old_table[name] == new_table[name]:
                continue
            if _span_covered(symbol_span(target, name), allowed):
                continue
            report.add(ERR, "E17", f"{change.path}#{name}",
                       f"公共符号 {name} 的签名从 `{old_table[name]}` 变成 `{new_table[name]}`，"
                       f"但变更条目的 scope 没声明这个符号")
        for name in sorted(set(old_table) - set(new_table)):
            if _span_covered(symbol_span(target, name), allowed):
                continue
            report.add(ERR, "E17", f"{change.path}#{name}",
                       f"公共符号 {name} 被删除或不再导出（原签名 `{old_table[name]}`）")

def _check_budget(root: Path, bundle: ChangeSet, report: Report) -> None:
    """E18: ΔLOC above B2, or a single file rewritten beyond B3."""
    if bundle.delta_loc > bundle.budget:
        report.add(ERR, "E18", "change set",
                   f"ΔLOC={bundle.delta_loc} 超过预算 {bundle.budget}"
                   f"（max({LOC_FLOOR}, {LOC_PER_ITEM} × {len(bundle.exec_items)} 个 exec 条目)）；"
                   f"超预算说明改动规模已经不能用规格变化解释")
    for change in bundle.code_changes():
        if change.status != "modified" or change.removed < REWRITE_MIN_LINES:
            continue
        old_source = head_source(root, change.path)
        if old_source is None:
            continue
        old_lines = len(old_source.splitlines())
        if old_lines < REWRITE_MIN_LINES:
            continue
        ratio = change.removed / old_lines
        if ratio > REWRITE_RATIO:
            report.add(ERR, "E18", change.path,
                       f"{change.path} 删除了 {change.removed}/{old_lines} 行（{ratio:.0%}），"
                       f"属整文件重写；重构请单独立一条 scope 写全的条目")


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
HOOK_CONFIG_NAME = "config.json"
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
    "E19": "没有对当前 specs 与 scoped code 生效的 accepted 证据；重新运行 `planctl review`，不要手写 evidence.json",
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

def baselinable(findings: list[Finding]) -> set[str]:
    """Fingerprints that may be inherited debt.

    E12/E14/E16/E19 are excluded: a failing accept, an edited assertion, or
    stale evidence are facts about now, not history. Baselining them would
    silently authorise a permanently violated spec.
    """
    return {fingerprint(item) for item in findings if item.code not in NO_BASELINE_CODES}

def fresh_findings(findings: list[Finding], known: set[str]) -> list[Finding]:
    fresh: list[Finding] = []
    for item in findings:
        if item.code in NO_BASELINE_CODES or fingerprint(item) not in known:
            fresh.append(item)
    return fresh


def _hook_path(root: Path) -> Path:
    return root / HOOK_DIR


def hook_config(root: Path) -> tuple[bool, str]:
    """Read the local hook config; a broken file is closed, not treated as true."""
    path = _hook_path(root) / HOOK_CONFIG_NAME
    if not path.is_file():
        return False, ""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return False, f"ignoring malformed {HOOK_DIR}/{HOOK_CONFIG_NAME}: {exc}"
    if not isinstance(data, dict) or data.get("version") != 1:
        return False, f"ignoring {HOOK_DIR}/{HOOK_CONFIG_NAME} with unknown schema"
    return bool(data.get("require_accepted")), ""


def save_hook_config(root: Path, require_accepted: bool) -> None:
    path = _hook_path(root) / HOOK_CONFIG_NAME
    _ensure_evidence_ignored(path.parent / EVIDENCE_NAME)
    data = {
        "version": 1,
        "require_accepted": bool(require_accepted),
    }
    _atomic_write(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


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


def _hook_decide(root: Path, session: str, event: str,
                 require_accepted: bool = False) -> tuple[int, str]:
    """Return (exit code, one-line outcome for the heartbeat)."""
    if not discover_projects(root):
        return 0, "allow:no-governed-project"

    try:
        report = check_tree(root, check_drift=False, require_accepted=require_accepted)
    except Exception as exc:  # never wedge the agent because the checker broke
        print(f"planctl hook: check failed ({exc}); allowing stop", file=sys.stderr)
        return 0, "allow:check-failed"

    errors = report.errors
    current = baselinable(errors)

    known = load_baseline(root)
    if known is None:
        save_baseline(root, current, note="auto-created on first hook run")
        always = [item for item in errors if item.code in NO_BASELINE_CODES]
        if always:
            print(
                f"planctl hook: {len(always)} finding(s) are never baselined ({', '.join(sorted(NO_BASELINE_CODES))})",
                file=sys.stderr,
            )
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

    fresh = fresh_findings(errors, known)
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
    print(json.dumps(decision, ensure_ascii=True))
    return 0, f"deny:new={len(fresh)}"


def cmd_hook(args: argparse.Namespace) -> int:
    """Lifecycle hook body: one JSON decision on stdout, diagnostics on stderr."""
    # A hook is read by the host as a UTF-8 stream, but a Windows process writes
    # its locale code page by default (cp936). Reconfigure both streams before
    # emitting anything so diagnostics cannot crash the host's reader thread.
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass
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
    require_accepted, config_note = hook_config(root)
    if config_note:
        print(f"planctl hook: {config_note}", file=sys.stderr)
    code, note = _hook_decide(root, session, event, require_accepted=require_accepted)
    # Only leave a trace in repositories that opted into governance. A repo with
    # no .planctl-hook state must stay byte-identical after a turn, which is what
    # the silence tests pin down; once installed, silence is no longer acceptable.
    if _hook_path(root).exists():
        _record_invocation(root, session, event, note)
    return code


def cmd_baseline(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    if args.reset:
        known = baselinable(check_tree(root, check_drift=False).errors)
        save_baseline(root, known, note="reset by hand")
        print(f"baseline reset: {len(known)} finding(s) now treated as pre-existing")
        return 0

    known = load_baseline(root)
    if known is None:
        print("no baseline yet; it is created automatically on the first hook run")
        return 0
    report = check_tree(root, check_drift=False)
    current = baselinable(report.errors)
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

    if not args.uninstall and args.require_accepted:
        problems = accepted_problems(root)
        if problems:
            print("planctl install-hooks: refusing --require-accepted because the evidence "
                  "is not currently accepted:", file=sys.stderr)
            for problem in problems[:8]:
                print(f"  - {problem}", file=sys.stderr)
            print("  run `planctl review` first (and freeze committed specs)", file=sys.stderr)
            return 2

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
        try:
            (_hook_path(root) / HOOK_CONFIG_NAME).unlink(missing_ok=True)
        except OSError:
            pass
        return 0

    _hook_path(root).mkdir(parents=True, exist_ok=True)
    _ensure_evidence_ignored(_hook_path(root) / EVIDENCE_NAME)
    save_hook_config(root, args.require_accepted)
    print(f"hook config: require_accepted={str(bool(args.require_accepted)).lower()}")

    if not _hook_path(root).joinpath(BASELINE_NAME).exists():
        known = baselinable(check_tree(root, check_drift=False).errors)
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
    print("  1. add a deliberate defect, e.g. a link to a non-existent docs/plans/<topic>.md")
    print("  2. finish the turn — a deny with the finding list means the gate executed")
    print(f"  3. whether it blocks or not, every invocation appends a line to {heartbeat}")
    print("     (a clean repository and a gate that never ran look identical in the transcript)")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    report = check_tree(root, stale_task_days=args.stale_days, check_drift=not args.no_drift,
                        spec_level=args.level, accept_timeout=args.accept_timeout,
                        accept_jobs=args.jobs, since=args.since, loc_budget=args.loc_budget,
                        native_tests=args.native_tests, require_accepted=args.require_accepted,
                        accept_runner=args.accept_runner)
    if args.json:
        print(json.dumps([f.as_dict() for f in report.findings], ensure_ascii=False, indent=2))
    else:
        for finding in report.findings:
            print(f"  [{finding.level.upper()} {finding.code}] {finding_location(finding)}: {finding.message}")
        print(f"planctl: {len(report.errors)} error(s), {len(report.warnings)} warning(s)")
        _print_verification_note(root, args.level, require_accepted=args.require_accepted)
    if report.errors:
        return 1
    if args.strict and report.warnings:
        return 1
    return 0

def _print_verification_note(root: Path, spec_level: str,
                             require_accepted: bool = False) -> None:
    """Never let a green L2 run read as "the spec was verified"."""
    if spec_level == "l0" or not (root / SPECS).is_dir():
        return
    items = [item for item in load_spec_items(root) if item.status == "active"]
    if not items:
        return
    if require_accepted and spec_level == "l2" and not accepted_problems(root):
        print("planctl: accepted evidence is fresh and complete for the current scoped code")
        return
    unverified = sum(1 for item in items if not item.accept or item.owner != "human")
    if spec_level == "l3":
        print(f"planctl: {len(items) - unverified} of {len(items)} active item(s) have an enforceable accept; "
              f"the rest stay unverified (see `planctl review`)")
    else:
        print(f"planctl: {len(items)} active item(s) NOT verified -- accept commands were not run "
              f"(level {spec_level}); use `--level l3` or `planctl review`")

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

def item_changes(root: Path, since: str = "HEAD") -> list[dict[str, str]]:
    """Item-level diff against the frozen snapshot -- no git, no line numbers.

    This is the section a human actually reads: "which decisions changed since
    anyone last agreed to them". Lines are deliberately not part of it.
    """
    rows: list[dict[str, str]] = []
    unfrozen: dict[str, int] = {}
    for spec_id, info in sorted(classify_items(root, since).items()):
        kind = str(info.get("kind", ""))
        if kind == "unfrozen":
            doc = str(info.get("doc", ""))
            unfrozen[doc] = unfrozen.get(doc, 0) + 1
            continue
        labels = [str(label) for label in (info.get("labels") or [])]
        if not labels:
            continue
        rows.append({
            "item": spec_id,
            "change": " / ".join(labels),
            "detail": str(info.get("detail", "")),
        })
    head = [
        {"item": doc, "change": "未冻结",
         "detail": f"{count} 条，缺 lock 文件，无法计算条目级 diff"}
        for doc, count in sorted(unfrozen.items())
    ]
    return head + rows

def _fmt_ratio(value: object) -> str:
    return "n/a" if value is None else f"{value:g}" if isinstance(value, float) else str(value)

def render_review(root: Path, bundle: EvidenceBundle, changes: list[dict[str, str]],
                  report: Report, title: str,
                  change_set: ChangeSet | None = None) -> str:
    numbers = bundle.numbers
    lines: list[str] = [
        f"# REVIEW — {title}",
        "",
        f"生成时间 {dt.datetime.now().isoformat(timespec='seconds')}，由 `planctl review` 生成。",
        "人只需要读这一份 + 条目级规格 diff；下面每一段都对应一类可机械判定的失效。",
        "",
        "## 1 规格变化（条目级，相对上次提交的规格）",
        "",
    ]
    if changes:
        lines.append("| 条目 | 变化 | 说明 |")
        lines.append("| --- | --- | --- |")
        for row in changes:
            lines.append(f"| {row['item']} | {row['change']} | {row['detail']} |")
    else:
        lines.append("无变化：所有条目与冻结快照一致。")

    lines += ["", "## 2 证据表", ""]
    ran = [entry for entry in bundle.evidence if entry.runs]
    if ran:
        lines.append("| 条目 | accept | rc | 耗时 | 命中文件 | 结果 |")
        lines.append("| --- | --- | --- | --- | --- | --- |")
        for entry in ran:
            for run in entry.runs:
                rc = "timeout" if run.timed_out else ("-" if run.rc is None else str(run.rc))
                hit = ", ".join(run.touched) if run.touched else "—"
                mark = "PASS" if accept_ok(run) else "FAIL"
                lines.append(f"| {entry.item.id} | {run.accept} | {rc} | {run.seconds:.1f}s | {hit} | {mark} |")
    else:
        lines.append("未执行任何 accept（条目无 accept、owner 非 human，或本次未执行）。")

    tails = [(entry.item.id, run) for entry in bundle.evidence
             for run in entry.runs if not accept_ok(run) and run.tail]
    if tails:
        lines += ["", "### 2.1 失败 accept 的输出尾部", ""]
        lines.append("失败只留一行摘要是不可归因的：瞬时、setup 级、成片 error 的现场"
                     "需要完整结尾才能定位。尾部只保留最后若干行并标注截断。")
        for item_id, run in tails:
            rc = "timeout" if run.timed_out else ("-" if run.rc is None else str(run.rc))
            lines += ["", f"**{item_id}/{run.accept}**（rc={rc}）", "", "```", run.tail, "```"]

    lines += ["", "## 3 未验证（E13）", ""]
    unverified = [entry for entry in bundle.evidence
                  if entry.item.status == "active" and entry.state in {"unverified", "pending-approval"}]
    if unverified:
        lines.append("| 条目 | 状态 | 原因 |")
        lines.append("| --- | --- | --- |")
        for entry in unverified:
            lines.append(f"| {entry.item.id} | {entry.state} | {entry.reason} |")
        lines.append("")
        lines.append("**未验证不等于通过。** 这些条目没有任何可机械信任的证据支撑。")
    else:
        lines.append("无：所有 active 条目都有触碰 scope 的 green accept。")

    skipped = [entry for entry in bundle.evidence if entry.state == "skipped"]
    if skipped:
        lines.append("")
        lines.append("**跳过（`--affected-only`）**：这些条目本轮没有变更、scope 内也没有代码改动，"
                     "因此没有重跑。间接破坏由第 5 段的原生测试兜底；没有原生测试时这个开关会被拒绝。")
        for entry in skipped:
            lines.append(f"- {entry.item.id}：{entry.reason}")

    lines += ["", "## 4 越界与超预算（E11/E15/E18）", ""]
    bounds = [finding for finding in report.findings if finding.code in {"E11", "E15", "E18"}]
    if bounds:
        for finding in bounds:
            lines.append(f"- **[`{finding.code}`]** {finding_location(finding)}：{finding.message}")
    else:
        evaluated = change_set is not None and change_set.git_ok
        if not evaluated:
            lines.append("未评估：本次没有运行变更集检查，或 git 无法给出 diff。**空不等于安全。**")
        elif not change_set.frozen:
            lines.append("未评估：规格尚未冻结，没有「本轮应该改什么」的基线。**先运行 `planctl freeze`。**")
        else:
            lines.append(f"无：{len(change_set.code_changes())} 个代码文件、ΔLOC={change_set.delta_loc}"
                         f"（预算 {change_set.budget}），全部落在 {len(change_set.exec_items)} 个 exec 条目的 scope 内。")
    if change_set is not None and change_set.exec_items:
        lines.append("")
        lines.append("exec 条目：" + "、".join(sorted(change_set.exec_items)))

    lines += ["", "## 5 回归栅栏（E16/E17）", ""]
    fence = [finding for finding in report.findings if finding.code in {"E16", "E17"}]
    if fence:
        for finding in fence:
            lines.append(f"- **[`{finding.code}`]** {finding_location(finding)}：{finding.message}")
    else:
        lines.append("E16（未变更条目的 accept 回归）与 E17（公共签名变化）：无 finding。")
    native = (bundle.numbers.get("native_tests") if isinstance(bundle.numbers, dict) else None)
    if isinstance(native, dict):
        mark = "PASS" if native.get("ok") else "FAIL"
        lines.append(f"- 原生测试 `{native.get('cmd')}` → {mark}"
                     f"（rc={native.get('rc')}, {native.get('seconds')}s）")
    else:
        lines.append("- 原生测试**未运行**：planctl 不能替你猜项目怎么跑测试，"
                     "`--native-tests \"<cmd>\"` 可开启。这一半是未验证的。")

    lines += ["", "## 6 冻结变更（E14，应为空）", ""]
    freeze_errors = [finding for finding in report.findings if finding.code == "E14" and finding.level == ERR]
    if freeze_errors:
        for finding in freeze_errors:
            lines.append(f"- {finding.message}")
        lines.append("")
        lines.append("冻结值变了、且不是人执行的 `freeze`，就是一次未经批准的断言放宽。")
    else:
        # An accept that changed *and* was re-frozen is not a finding: it is the
        # intended flow. Saying so explicitly beats leaving the section empty
        # while section 1 shows an accept change, which reads like a contradiction.
        changed_accepts = [row for row in changes if "accept" in row["change"]]
        if changed_accepts:
            lines.append("冻结值未被篡改（没有断言文件漂移）。以下 accept 变化已经过人重新 `freeze`：")
            for row in changed_accepts:
                lines.append(f"- {row['item']}：{row['detail']}")
            lines.append("")
            lines.append("它们出现在第 1 段，是因为它们相对上次提交变了 —— 那是本轮的输入，不是违规。")
        else:
            lines.append("无：不存在未经冻结的 accept 变更，也没有断言文件漂移。")

    lines += ["", "## 7 数字", ""]
    lines.append(f"- `ΔLOC` = {_fmt_ratio(numbers.get('delta_loc'))}（tracked + untracked code）")
    lines.append(f"- `blast_ratio` = {_fmt_ratio(numbers.get('blast_ratio'))}"
                 f"（ΔLOC / active scope 的 {numbers.get('scope_lines', 0)} 行）")
    lines.append(f"- `unverified_ratio` = {_fmt_ratio(numbers.get('unverified_ratio'))}"
                 f"（未验证 {int(numbers.get('unverified', 0)) + int(numbers.get('pending-approval', 0))}"
                 f" / active {numbers.get('active', 0)}）")
    lines.append("- `review_surface_ratio` = {{RSR}}（本文件行数 / ΔLOC）")
    text = "\n".join(lines) + "\n"

    delta_loc = numbers.get("delta_loc")
    surface = len(text.splitlines()) / delta_loc if isinstance(delta_loc, int) and delta_loc > 0 else None
    text = text.replace("{{RSR}}", _fmt_ratio(surface))
    numbers["review_surface_ratio"] = surface
    return text

# ---------------------------------------------------------- task package (P3)
#
# `delta` is the point where the human stops writing prompts. The spec already
# says what should be true; the delta says what changed in it, and what code that
# change is allowed to touch. Everything not listed is invisible on purpose: an
# agent cannot wander into code it was never shown, and a reviewer's surface is
# the delta itself rather than the whole repository.

LANG_BY_SUFFIX = {".py": "python", ".ts": "ts", ".tsx": "tsx", ".js": "js",
                  ".jsx": "jsx", ".go": "go", ".rs": "rust", ".java": "java",
                  ".rb": "ruby", ".yaml": "yaml", ".yml": "yaml", ".toml": "toml"}

def _scope_slice(root: Path, reference: str, limit: int = 40, pad: int = 2) -> str:
    """The smallest useful piece of code: the symbol, plus a little context."""
    path_text, symbol = spec_reference(reference)
    target = root / path_text
    if not target.is_file():
        return f"### {reference}\n（文件不存在）\n"
    try:
        lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return f"### {reference}\n（无法读取）\n"
    language = LANG_BY_SUFFIX.get(target.suffix, "")
    span = symbol_span(target, symbol) if symbol else None
    if span is None:
        if symbol:
            return f"### {reference}\n（符号不存在；E10 应已报错）\n"
        low, high = 1, min(len(lines), limit)
        label = f"{path_text} (文件级 scope，仅前 {high} 行)"
    else:
        low = max(1, span[0] - pad)
        high = min(len(lines), max(span[1] + pad, low), low + limit)
        label = f"{path_text}#{symbol} ({low}-{high})"
    body = "\n".join(f"{number:5d}  {lines[number - 1]}" for number in range(low, high + 1))
    return f"### {label}\n```{language}\n{body}\n```\n"

def _prose_diff(old: str, new: str, limit: int = 24) -> list[str]:
    """Line-level before/after, with the unchanged context dropped.

    The whole point of the delta is that nobody reads the document twice: the
    reviewer sees the paragraphs that moved, and nothing else. `n=0` is what
    makes it "only the inconsistent part" rather than "the document again".
    """
    old_lines = [line.strip() for line in old.splitlines() if line.strip()]
    new_lines = [line.strip() for line in new.splitlines() if line.strip()]
    body = [line for line in difflib.unified_diff(old_lines, new_lines, lineterm="", n=0)
            if not line.startswith(("---", "+++"))]
    if len(body) > limit:
        hidden = len(body) - limit
        body = body[:limit] + [f"… 另有 {hidden} 行差异，见源文件"]
    return body


def render_delta(root: Path, bundle: ChangeSet,
                 classes: dict[str, dict[str, object]], slices: bool = True) -> str:
    topics = sorted({str(info.get("topic", "")) for info in classes.values() if info.get("topic")})
    title = ", ".join(topics) or "specs"
    code = bundle.code_changes()
    lines = [
        f"# SPEC DELTA — {title}, {dt.date.today().isoformat()}",
        "",
        f"生成自 `git diff {bundle.since}`：{len(code)} 个代码文件，ΔLOC={bundle.delta_loc}。",
        "这份文件是给 agent 的任务包，也是给人的摘要。**未列出的条目与符号视为不可见。**",
        "",
        "## 变更条目（exec） — 只有这些条目的 scope 内可以动代码",
        "",
    ]
    exec_rows = [(spec_id, classes[spec_id]) for spec_id in bundle.exec_items]
    if exec_rows:
        for spec_id, info in sorted(exec_rows):
            lines.append(f"- **{spec_id}** {_delta_verb(info)}：{info.get('detail') or '无细节'}")
    else:
        lines.append("无。**本轮不允许改动任何代码**；改了就是 E15。")

    lines += ["", "## 纯措辞（textual） — 零代码改动", ""]
    if bundle.textual_items:
        for spec_id in sorted(bundle.textual_items):
            lines.append(f"- **{spec_id}**：{classes[spec_id].get('detail') or ''}")
    else:
        lines.append("无。")

    lines += ["", "## 不可执行（unsupported） — 必须先补 accept", ""]
    if bundle.unsupported_items:
        for spec_id in sorted(bundle.unsupported_items):
            lines.append(f"- **{spec_id}**：{classes[spec_id].get('detail') or ''}")
        lines.append("")
        lines.append("这些条目的正文变了，但没有任何可执行的判定跟着变，机器因此无法知道代码该不该动。")
    else:
        lines.append("无。")

    prose_rows = [(spec_id, info) for spec_id, info in sorted(classes.items())
                  if "new_body" in info]
    lines += ["", "## 正文变化（before / after） — 只贴不一致的部分", ""]
    if prose_rows:
        for spec_id, info in prose_rows:
            changed = _prose_diff(str(info.get("old_body", "")), str(info.get("new_body", "")))
            lines.append(f"### {spec_id}  {_delta_verb(info)}")
            lines.append("")
            if changed:
                lines.append("```diff")
                lines.extend(changed)
                lines.append("```")
            else:
                lines.append("正文只有空白/换行变化，语义未动。")
            lines.append("")
    else:
        lines.append("无：本轮只有 accept/scope 变化，正文未动。")

    hidden = sorted(spec_id for spec_id, info in classes.items()
                    if str(info.get("kind", "")) in {"unchanged", "inactive"})
    lines += ["", "## 不可见（未变更，改动即越界）", ""]
    lines.append(", ".join(hidden) if hidden else "无其他条目。")

    lines += ["", "## 约束", ""]
    allowed: list[str] = []
    for path, spans in sorted(bundle.allowed_spans.items()):
        for start, end in spans:
            allowed.append(f"{path}（整文件）" if end == 10 ** 9 else f"{path}#L{start}-{end}")
    lines.append("- 允许修改的符号：" + (", ".join(f"`{entry}`" for entry in allowed) if allowed else "**无**"))
    lines.append(f"- ΔLOC 预算：{bundle.budget} 行"
                 f"（{len(bundle.exec_items)} 个 exec 条目，默认 {LOC_PER_ITEM} 行/条；"
                 f"条目可在 spec 块里用 `budget:` 声明更大的改动面），当前 {bundle.delta_loc}")
    guards = sorted({path for path in bundle.declared_by if protected_reason(path)} |
                    {affected.path for affected in code if protected_reason(affected.path)})
    lines.append("- 受保护区（需 scope 显式声明）：" + (", ".join(f"`{g}`" for g in guards) if guards else "无"))
    lines.append("- 未列出的条目与符号视为不可见；越界会被 E11 拦下")
    lines.append("- 不得修改 accept 与 lock.json（E14）；需要扩大改动面请走 `planctl expand`")
    lines.append(f"- 单文件删除超过 {REWRITE_RATIO:.0%} 视为整文件重写（E18）；重构请单独立项")

    if slices:
        lines += ["", "## 代码切片（仅 scope 内）", ""]
        if bundle.exec_items:
            seen: set[str] = set()
            for spec_id in sorted(bundle.exec_items):
                info = classes[spec_id]
                item = info.get("item")
                if item is None:
                    continue
                for reference in getattr(item, "scope", []):
                    if reference in seen:
                        continue
                    seen.add(reference)
                    lines.append(_scope_slice(root, reference).rstrip())
                    lines.append("")
        else:
            lines.append("无（没有 exec 条目）。")
    return "\n".join(lines).rstrip() + "\n"

def _delta_verb(info: dict[str, object]) -> str:
    labels = [str(label) for label in (info.get("labels") or [])]
    if "删除" in labels:
        return "删除"
    if "新增" in labels:
        return "新增"
    return "修改"

def cmd_delta(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    if not (root / SPECS).is_dir():
        raise SystemExit(f"{SPECS} not found under {root.as_posix()}")
    report = Report()
    check_specs(root, report)
    bundle = check_change_set(root, report, since=args.since, loc_budget=args.loc_budget)
    classes = classify_items(root, args.since)
    text = render_delta(root, bundle, classes, slices=not args.no_slices)

    out = Path(args.out) if args.out else Path("SPEC-DELTA.md")
    target = out if out.is_absolute() else root / out
    target.write_text(text, encoding="utf-8")
    print(f"planctl delta: exec={len(bundle.exec_items)} textual={len(bundle.textual_items)} "
          f"unsupported={len(bundle.unsupported_items)} ΔLOC={bundle.delta_loc}/{bundle.budget}")
    print(f"  -> {target.relative_to(root).as_posix() if target.is_relative_to(root) else target.as_posix()}"
          f" ({len(text.splitlines())} lines)")
    for finding in report.findings:
        print(f"  [{finding.level.upper()} {finding.code}] {finding_location(finding)}: {finding.message}")
    if args.json:
        print(json.dumps({
            "exec": bundle.exec_items, "textual": bundle.textual_items,
            "unsupported": bundle.unsupported_items,
            "delta_loc": bundle.delta_loc, "budget": bundle.budget,
            "findings": [item.as_dict() for item in report.findings],
        }, ensure_ascii=False, indent=2))
    return 1 if report.errors else 0

def proposals_path(root: Path, topic: str) -> Path:
    return root / SPECS / f"{topic}.expand.json"

def load_proposals(root: Path, topic: str) -> list[dict]:
    target = proposals_path(root, topic)
    if not target.is_file():
        return []
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    items = data.get("proposals") if isinstance(data, dict) else None
    return [entry for entry in items if isinstance(entry, dict)] if isinstance(items, list) else []

def _append_scope_entry(path: Path, item_id: str, reference: str) -> tuple[bool, str]:
    """Insert one scope line into an item's fenced block, preserving everything else."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        return False, f"cannot read {path.name}: {exc}"
    head = re.compile(rf"^##\s+{re.escape(item_id)}(?:\s|$)")
    start = next((index for index, line in enumerate(lines) if head.match(line)), None)
    if start is None:
        return False, f"{item_id} not found in {path.name}"
    end = len(lines)
    for index in range(start + 1, len(lines)):
        if lines[index].startswith("## "):
            end = index
            break
    scope_index = next((index for index in range(start, end)
                        if re.match(r"^scope:\s*$", lines[index])), None)
    if scope_index is None:
        inline = next((index for index in range(start, end)
                       if re.match(r"^scope:\s*\[", lines[index])), None)
        if inline is not None:
            return False, f"{item_id} uses an inline scope list; add {reference!r} to it by hand"
        return False, f"{item_id} has no scope field"
    last_entry = None
    index = scope_index + 1
    while index < end and re.match(r"^\s+-\s+", lines[index]):
        last_entry = index
        index += 1
    insert_at = (last_entry + 1) if last_entry is not None else (scope_index + 1)
    lines.insert(insert_at, f"  - {reference}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return True, "ok"

def cmd_expand(args: argparse.Namespace) -> int:
    """Widening a scope is a spec change, so it is requested, recorded, then applied by a human."""
    root = Path(args.root).resolve()
    if not (root / SPECS).is_dir():
        raise SystemExit(f"{SPECS} not found under {root.as_posix()}")

    if args.list:
        found = 0
        for doc in iter_spec_docs(root):
            topic = spec_topic(doc.rel)
            for entry in load_proposals(root, topic):
                found += 1
                print(f"  [{entry.get('status', 'pending')}] {entry.get('item')} += "
                      f"{', '.join(str(x) for x in entry.get('add', []))}  ({entry.get('reason', '')})")
        if not found:
            print("planctl expand: no pending proposals")
        return 0

    if args.apply:
        applied = skipped = 0
        for doc in iter_spec_docs(root):
            topic = spec_topic(doc.rel)
            proposals = load_proposals(root, topic)
            if not proposals:
                continue
            remaining: list[dict] = []
            for entry in proposals:
                if str(entry.get("status", "pending")) != "pending":
                    continue
                item_id = str(entry.get("item", ""))
                for reference in entry.get("add", []):
                    ok, note = _append_scope_entry(root / doc.rel, item_id, str(reference))
                    if ok:
                        applied += 1
                    else:
                        skipped += 1
                        print(f"  [SKIP] {item_id} += {reference}: {note}")
                        remaining.append(entry)
                        break
            target = proposals_path(root, topic)
            if remaining:
                target.write_text(json.dumps({"version": 1, "proposals": remaining},
                                             ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            elif target.is_file():
                target.unlink()
        print(f"planctl expand: applied {applied}, skipped {skipped}")
        if applied:
            print("scope 变了 ⇒ 条目属 exec。现在重新 freeze：`planctl freeze --topic <t>`")
        return 0 if not skipped else 1

    item_id = (args.item or "").strip()
    additions = [entry for entry in (args.add or []) if entry.strip()]
    if not item_id or not additions:
        raise SystemExit("usage: planctl expand --item REQ-003 --add path#symbol --reason \"why\"")

    item = next((candidate for candidate in load_spec_items(root) if candidate.id == item_id), None)
    if item is None:
        raise SystemExit(f"item {item_id} not found under {SPECS}")

    for reference in additions:
        path_text, symbol = spec_reference(reference)
        target = root / path_text
        if not path_text or not target.is_file():
            raise SystemExit(f"scope target does not exist: {reference}")
        if symbol and not symbol_present(target, symbol):
            raise SystemExit(f"symbol {symbol!r} not found in {path_text}")

    topic = spec_topic(item.doc)
    proposals = load_proposals(root, topic)
    proposals.append({
        "item": item_id,
        "add": additions,
        "reason": args.reason or "",
        "requested_at": dt.datetime.now().isoformat(timespec="seconds"),
        "status": "pending",
        "scope_before": list(item.scope),
        "scope_after": list(item.scope) + additions,
    })
    target_path = proposals_path(root, topic)
    target_path.write_text(json.dumps({"version": 1, "proposals": proposals},
                                      ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"planctl expand: proposal recorded -> {target_path.relative_to(root).as_posix()}")
    print(f"  {item_id} scope {list(item.scope)} -> {list(item.scope) + additions}")
    print("  这是一次规格变更：人审过理由后执行 `planctl expand --apply`，再 `planctl freeze`")
    return 0


def cmd_freeze(args: argparse.Namespace) -> int:
    """Human action: record the assertion digests that the spec is held to."""
    root = Path(args.root).resolve()
    if not (root / SPECS).is_dir():
        raise SystemExit(f"{SPECS} not found under {root.as_posix()}")
    topic = (args.topic or "").strip()
    doc = next((candidate for candidate in iter_spec_docs(root) if spec_topic(candidate.rel) == topic), None)
    if doc is None:
        raise SystemExit(f"{SPECS}/{topic}.md not found")

    items = parse_spec_doc(doc)
    if not items:
        raise SystemExit(f"{doc.rel} declares no items; nothing to freeze")

    report = Report()
    check_specs(root, report, only_doc=doc.rel)
    if report.errors:
        for finding in report.errors:
            print(f"  [ERROR {finding.code}] {finding_location(finding)}: {finding.message}")
        if not args.force:
            print(f"planctl freeze: refused -- {len(report.errors)} structural error(s) in {doc.rel}")
            return 1

    witnesses: dict[str, dict[str, str]] = {}
    if not args.no_run:
        entries = collect_evidence(root, [item for item in items if item.status == "active"],
                                   timeout=args.accept_timeout, jobs=args.jobs, execute=True,
                                   runner=args.accept_runner)
        failed = [entry for entry in entries if entry.state == "failed"]
        unverified = [entry for entry in entries if entry.state == "unverified" and entry.item.accept]
        for entry in failed:
            print(f"  [FAIL {entry.item.id}] {entry.reason}")
        for entry in unverified:
            print(f"  [UNVERIFIED {entry.item.id}] {entry.reason}")
        if failed and not args.force:
            print(f"planctl freeze: refused -- {len(failed)} accept(s) fail right now; "
                  f"freezing a false spec would make the gate permanently red")
            return 1
        witnesses = {entry.item.id: entry.witnesses for entry in entries if entry.witnesses}
        if not entries:
            print("planctl freeze: no active human-owned item to run")

    data = build_lock(root, doc, items, witnesses)
    target = lock_path(root, topic)
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    frozen = data["items"]
    print(f"froze {len(frozen)} item(s) of {topic} -> {target.relative_to(root).as_posix()}")
    for spec_id in sorted(frozen):
        print(f"  {spec_id} accept={frozen[spec_id]['accept_digest']}"
              f" ({len(frozen[spec_id]['accept'])} command(s),"
              f" {len(frozen[spec_id]['signatures'])} signature(s),"
              f" {len(witnesses.get(spec_id, {}))} witness file(s))")
    if args.no_run:
        print("note: --no-run freezes the accept text only; assertion files need a real run to be witnessed")
    print("commit the lock file: it is the thing E14 compares against")
    return 0

def project_title(root: Path) -> str:
    """Stable name for evidence headers: pyproject `[project].name`, else the checkout dir.

    The checkout directory is a property of *this* clone, not of the project: the
    same commit reviewed locally (`align-kit`) and in CI (`specripple`) would
    otherwise produce REVIEW headers that cannot be diffed line by line.
    """
    pyproject = root / "pyproject.toml"
    try:
        lines = pyproject.read_text(encoding="utf-8").splitlines()
    except OSError:
        return root.name
    in_project = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            in_project = stripped == "[project]"
            continue
        if not in_project:
            continue
        match = re.match(r"""name\s*=\s*(["'])(.*?)\1\s*(?:#.*)?$""", stripped)
        if match:
            return match.group(2)
    return root.name

def cmd_review(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    if not (root / SPECS).is_dir():
        raise SystemExit(f"{SPECS} not found under {root.as_posix()}")

    report = Report()
    check_specs(root, report)
    change_set = check_change_set(root, report, since=args.since, loc_budget=args.loc_budget)

    skip: dict[str, str] = {}
    if args.affected_only:
        if not args.native_tests:
            # Refuse rather than silently weaken the fence: with no independent
            # oracle, skipping an item means "we did not look", not "it is fine".
            print("planctl review: --affected-only needs --native-tests \"<cmd>\" -- "
                  "skipping unchanged items is only honest when something else still runs",
                  file=sys.stderr)
            return 2
        classes = classify_items(root, args.since)
        changed_ids = {spec_id for spec_id, info in classes.items()
                       if str(info.get("kind", "")) in {"exec", "textual", "unsupported"}}
        code_paths = {change.path for change in change_set.code_changes()}
        for item in load_spec_items(root):
            if item.status != "active" or item.id in changed_ids:
                continue
            files = {reference.split("#", 1)[0] for reference in item.scope}
            if files & code_paths:
                continue
            skip[item.id] = "未受影响：scope 内文件本轮未改动；间接破坏由原生测试兜底"

    bundle = check_evidence(root, report, execute=not args.no_run,
                            timeout=args.accept_timeout, jobs=args.jobs,
                            changed=set(change_set.exec_items),
                            native_tests=args.native_tests,
                            skipped=skip, runner=args.accept_runner)
    changes = item_changes(root, args.since)
    text = render_review(root, bundle, changes, report, args.title or project_title(root), change_set)

    out = Path(args.out) if args.out else Path("REVIEW.md")
    target = out if out.is_absolute() else root / out
    target.write_text(text, encoding="utf-8")

    numbers = bundle.numbers
    evidence = None
    try:
        evidence = write_evidence(root, bundle, report, change_set)
    except OSError as exc:
        print(f"planctl review: could not write {HOOK_DIR}/{EVIDENCE_NAME}: {exc}", file=sys.stderr)

    print(f"planctl review: {numbers.get('active', 0)} active -- "
          f"{numbers.get('verified', 0)} verified, {numbers.get('failed', 0)} failed, "
          f"{numbers.get('unverified', 0)} unverified, {numbers.get('pending-approval', 0)} pending approval")
    print(f"  -> {target.relative_to(root).as_posix() if target.is_relative_to(root) else target.as_posix()}"
          f" ({len(text.splitlines())} lines)")
    if evidence is not None:
        status = "accepted" if evidence.get("accepted") else f"NOT accepted: {evidence.get('reason')}"
        print(f"  evidence -> {HOOK_DIR}/{EVIDENCE_NAME} ({status})")
    print(f"  numbers: dLOC={_fmt_ratio(numbers.get('delta_loc'))}"
          f" blast={_fmt_ratio(numbers.get('blast_ratio'))}"
          f" unverified={_fmt_ratio(numbers.get('unverified_ratio'))}"
          f" surface={_fmt_ratio(numbers.get('review_surface_ratio'))}")
    for finding in report.findings:
        print(f"  [{finding.level.upper()} {finding.code}] {finding_location(finding)}: {finding.message}")
    if args.json:
        print(json.dumps({"numbers": numbers,
                          "findings": [f.as_dict() for f in report.findings],
                          "accepted": bool(evidence and evidence.get("accepted")),
                          "reason": evidence.get("reason") if evidence else "evidence not written"},
                         ensure_ascii=False, indent=2))
    return 1 if report.errors else 0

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
    p.add_argument("--level", choices=["l0", "l1", "l2", "l3"], default="l2",
                   help="l0 plans only, l2 adds specs (default), l3 also runs accept commands")
    p.add_argument("--accept-timeout", type=float, default=ACCEPT_TIMEOUT)
    p.add_argument("--jobs", type=int, default=ACCEPT_JOBS, help="accept commands to run concurrently")
    p.add_argument("--since", default="HEAD", help="git ref to diff the change set against (default HEAD)")
    p.add_argument("--loc-budget", type=int, default=None, help="override the B2 ΔLOC budget")
    p.add_argument("--native-tests", default="", help="command for the project's own suite (E16)")
    p.add_argument("--require-accepted", action="store_true",
                   help="require fresh, fully verified evidence from `planctl review` (E19)")
    p.add_argument("--accept-runner", choices=sorted(ACCEPT_RUNNERS), default=ACCEPT_RUNNER_DEFAULT,
                   help="how accept commands run: whitelist (default) or legacy shell")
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

    p = sub.add_parser("freeze", help="freeze accept digests + signatures into <topic>.lock.json (human)")
    p.add_argument("--topic", required=True)
    p.add_argument("--no-run", action="store_true", help="freeze without running the accepts first")
    p.add_argument("--force", action="store_true", help="freeze even if checks or accepts fail")
    p.add_argument("--accept-timeout", type=float, default=ACCEPT_TIMEOUT)
    p.add_argument("--jobs", type=int, default=ACCEPT_JOBS)
    p.add_argument("--accept-runner", choices=sorted(ACCEPT_RUNNERS), default=ACCEPT_RUNNER_DEFAULT,
                   help="how accept commands run: whitelist (default) or legacy shell")
    p.set_defaults(func=cmd_freeze)

    p = sub.add_parser("review", help="run L3 and write the review package (REVIEW.md)")
    p.add_argument("--out", default="", help="output path (default: REVIEW.md at the project root)")
    p.add_argument("--title", default="")
    p.add_argument("--no-run", action="store_true", help="collect evidence without executing accepts")
    p.add_argument("--accept-timeout", type=float, default=ACCEPT_TIMEOUT)
    p.add_argument("--jobs", type=int, default=ACCEPT_JOBS)
    p.add_argument("--since", default="HEAD", help="git ref to diff the change set against")
    p.add_argument("--loc-budget", type=int, default=None)
    p.add_argument("--native-tests", default="", help="command for the project's own suite (E16)")
    p.add_argument("--accept-runner", choices=sorted(ACCEPT_RUNNERS), default=ACCEPT_RUNNER_DEFAULT,
                   help="how accept commands run: whitelist (default) or legacy shell")
    p.add_argument("--affected-only", action="store_true",
                   help="skip unchanged items whose scope files did not change "
                        "(requires --native-tests: skipping is only honest when "
                        "something independent still runs)")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_review)

    p = sub.add_parser("delta", help="generate SPEC-DELTA.md: the task package for this turn")
    p.add_argument("--since", default="HEAD", help="git ref to diff against (default HEAD)")
    p.add_argument("--out", default="", help="output path (default: SPEC-DELTA.md at the project root)")
    p.add_argument("--loc-budget", type=int, default=None)
    p.add_argument("--no-slices", action="store_true", help="omit the in-scope code slices")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_delta)

    p = sub.add_parser("expand", help="request a wider scope for one item (a spec change)")
    p.add_argument("--item", default="", help="item id, e.g. REQ-003")
    p.add_argument("--add", nargs="*", default=None, help="path or path#symbol to add")
    p.add_argument("--reason", default="", help="why the scope has to grow")
    p.add_argument("--apply", action="store_true", help="write pending proposals into the spec document")
    p.add_argument("--list", action="store_true", help="list pending proposals")
    p.set_defaults(func=cmd_expand)

    p = sub.add_parser("list", help="list documents and their state")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("install-hooks", help="wire the gate into agent lifecycle hooks")
    p.add_argument("--uninstall", action="store_true")
    p.add_argument("--python", default="", help="interpreter to record in the hook command")
    p.add_argument("--timeout", type=int, default=30)
    p.add_argument("--settings-dir", nargs="*", default=None,
                   help="project settings dir(s) to write (default: whichever of .codebuddy/.workbuddy exist)")
    p.add_argument("--require-accepted", action="store_true",
                   help="make the hook require fresh accepted evidence (refuses install until evidence is ready)")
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
