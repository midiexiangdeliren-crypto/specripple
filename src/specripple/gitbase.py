"""Entry-level Git baseline: what changed, and what a deleted entry used to be.

Everything else in this package reads the working tree. That answers "what is
true now" but not "which entries did this change touch", and once an entry is
deleted it cannot answer "who still points at it" at all -- which is exactly
when the question matters. Both come from a revision.

Deliberately narrow: this maps `git diff` over `artifacts/` back to entry ids.
It does not look at code, and it does not decide whether a change is
significant.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from .models import Entry
from .repo import parse_entry_text

ARTIFACTS = "artifacts"


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
    )


def is_git_repo(root: Path) -> bool:
    """True only when ``root`` *is* the repository root, not merely inside one.

    Git would happily answer for an enclosing repository, which makes a project
    that lives inside someone else's checkout look governed by that checkout's
    history. The baseline must describe this project, so the toplevel has to
    match -- and a mismatch is reported instead of silently reading the wrong
    history.
    """
    try:
        proc = _git(root, "rev-parse", "--show-toplevel")
    except (OSError, subprocess.SubprocessError):
        return False
    if proc.returncode != 0:
        return False
    toplevel = Path(proc.stdout.strip())
    try:
        return toplevel.resolve() == root.resolve()
    except OSError:
        return False


def _file_at(root: Path, rev: str, path: str) -> str | None:
    proc = _git(root, "show", f"{rev}:{path}")
    return proc.stdout if proc.returncode == 0 else None


def entry_at_revision(root: Path, rev: str, path: str) -> Entry | None:
    """Parse the entry as it existed at ``rev``. None when it cannot be read."""
    text = _file_at(root, rev, path)
    if text is None:
        return None
    try:
        return parse_entry_text(text, Path(path))
    except ValueError:
        return None


def changed_artifacts(root: Path, since: str = "HEAD") -> dict:
    """Classify entry files changed between ``since`` and the working tree.

    Renames show up as deleted + added on purpose: pretending a move is one
    event would hide which id stopped existing under its old path.
    """
    if not is_git_repo(root):
        raise ValueError(f"{root.as_posix()}: not a git repository root, cannot diff against a baseline")
    proc = _git(root, "diff", "--name-status", "--no-color", "--no-ext-diff", since, "--", ARTIFACTS)
    if proc.returncode != 0:
        raise ValueError(f"git diff {since} failed: {proc.stderr.strip() or 'unknown error'}")

    result: dict[str, list[dict]] = {"added": [], "modified": [], "deleted": []}
    for line in proc.stdout.splitlines():
        fields = line.split("\t")
        if len(fields) < 2:
            continue
        status = fields[0][0]
        if status == "A":
            path = fields[1]
            entry = _entry_now(root, path)
            if entry:
                result["added"].append({"id": entry.id, "path": path})
        elif status == "M":
            path = fields[1]
            entry = _entry_now(root, path)
            if entry:
                result["modified"].append({"id": entry.id, "path": path})
        elif status == "D":
            path = fields[1]
            entry = entry_at_revision(root, since, path)
            if entry:
                result["deleted"].append({"id": entry.id, "path": path})
        elif status == "R" and len(fields) >= 3:
            old_path, new_path = fields[1], fields[2]
            old = entry_at_revision(root, since, old_path)
            new = _entry_now(root, new_path)
            if old:
                result["deleted"].append({"id": old.id, "path": old_path})
            if new:
                result["added"].append({"id": new.id, "path": new_path})
    for key in result:
        result[key].sort(key=lambda item: (item["id"], item["path"]))

    # A brand-new entry is untracked, so `git diff` never mentions it. Omitting
    # untracked files would hide the most common case of all: adding an entry.
    untracked = _git(root, "ls-files", "--others", "--exclude-standard", "--", ARTIFACTS)
    if untracked.returncode == 0:
        for path in untracked.stdout.splitlines():
            if not path.endswith(".md"):
                continue
            entry = _entry_now(root, path)
            if entry and all(item["id"] != entry.id for item in result["added"]):
                result["added"].append({"id": entry.id, "path": path})
        result["added"].sort(key=lambda item: (item["id"], item["path"]))
    return result


def _entry_now(root: Path, path: str) -> Entry | None:
    target = root / path
    if not target.is_file():
        return None
    try:
        return parse_entry_text(target.read_text(encoding="utf-8"), Path(path))
    except ValueError:
        return None


def find_entry_at_revision(root: Path, rev: str, artifact_id: str) -> Entry | None:
    """Locate an entry by id in a revision. Used when it is gone from the tree."""
    if not is_git_repo(root):
        return None
    listing = _git(root, "ls-tree", "-r", "--name-only", rev, "--", ARTIFACTS)
    if listing.returncode != 0:
        return None
    for path in listing.stdout.splitlines():
        if not path.endswith(".md"):
            continue
        entry = entry_at_revision(root, rev, path)
        if entry is not None and entry.id == artifact_id:
            return entry
    return None
