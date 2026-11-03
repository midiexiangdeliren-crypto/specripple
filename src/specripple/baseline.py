"""Assertion baseline: freeze the assertion set so weakening is visible.

`verify` checks the *current* assertions.yaml. That answers "is anything
failing", not "did anyone quietly delete or loosen an assertion". This module
frozen the set itself, so the second question becomes a reviewable diff.

Identity is the normalised field tuple, not the position in the file: reordering
is not a change, editing content is.
"""

from __future__ import annotations

import json
from pathlib import Path

BASELINE_DIR = ".specmap"
BASELINE_FILE = "assertions-baseline.json"
BASELINE_VERSION = 1
IDENTITY_FIELDS = ("checker", "file", "text", "pattern", "command", "timeout")


def baseline_path(project_root: Path) -> Path:
    return project_root / BASELINE_DIR / BASELINE_FILE


def canonical(assertion: object) -> dict:
    """Normalise an Assertion (or a plain dict) into a comparable dict."""
    get = assertion.get if isinstance(assertion, dict) else lambda key, default=None: getattr(
        assertion, key, default
    )
    timeout = get("timeout", 120.0)
    return {
        "checker": str(get("checker", "") or ""),
        "file": str(get("file", "") or ""),
        "text": str(get("text", "") or ""),
        "pattern": str(get("pattern", "") or ""),
        "command": str(get("command", "") or ""),
        "timeout": float(timeout if timeout is not None else 120.0),
    }


def _key(item: dict) -> str:
    return json.dumps([item[field] for field in IDENTITY_FIELDS], ensure_ascii=False)


def load_baseline(project_root: Path) -> dict | None:
    """Return the baseline, or None when there is none.

    A malformed file raises: silently treating corruption as "no baseline"
    would disable the protection exactly when someone tampered with it.
    """
    path = baseline_path(project_root)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path.as_posix()}: invalid baseline JSON: {exc}") from exc
    if not isinstance(data, dict) or data.get("version") != BASELINE_VERSION:
        raise ValueError(f"{path.as_posix()}: unsupported baseline (expected version {BASELINE_VERSION})")
    groups = data.get("assertions")
    if not isinstance(groups, dict):
        raise ValueError(f"{path.as_posix()}: 'assertions' must be an object")
    baseline = {
        "frozen_at": str(data.get("frozen_at", "")),
        "reason": str(data.get("reason", "")),
        "assertions": {},
    }
    for group in ("fail_to_pass", "pass_to_pass"):
        items = groups.get(group) or []
        if not isinstance(items, list):
            raise ValueError(f"{path.as_posix()}: {group} must be a list")
        baseline["assertions"][group] = [canonical(item) for item in items]
    return baseline


def write_baseline(project_root: Path, groups: dict, today: str, reason: str) -> Path:
    path = baseline_path(project_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": BASELINE_VERSION,
        "frozen_at": today,
        "reason": reason,
        "assertions": {
            group: [canonical(item) for item in groups.get(group, [])]
            for group in ("fail_to_pass", "pass_to_pass")
        },
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def _pair_by_file(extra_current: list[dict], extra_baseline: list[dict]) -> tuple[list, list]:
    """Pair leftovers that share a target file, so a rewrite shows as modified.

    Matching on the whole tuple would report every edit as remove+add, which
    hides intent: "file_contains -> file_exists on the same file" is a
    weakening, and it should read as one.
    """
    modified: list[tuple[dict, dict]] = []
    remaining = list(extra_baseline)
    still_added: list[dict] = []
    for current_item in extra_current:
        for position, baseline_item in enumerate(remaining):
            if baseline_item["file"] and baseline_item["file"] == current_item["file"]:
                modified.append((baseline_item, current_item))
                remaining.pop(position)
                break
        else:
            still_added.append(current_item)
    return modified, remaining, still_added


def diff(current_groups: dict, baseline: dict) -> dict:
    """Classify the assertion set against the baseline: added/removed/modified."""
    result: dict = {"added": [], "removed": [], "modified": []}
    for group in ("fail_to_pass", "pass_to_pass"):
        current = [canonical(item) for item in current_groups.get(group, [])]
        frozen = [canonical(item) for item in (baseline.get("assertions", {}).get(group) or [])]

        current_by_key = {_key(item): item for item in current}
        frozen_by_key = {_key(item): item for item in frozen}
        unchanged = set(current_by_key) & set(frozen_by_key)

        extra_current = [item for key, item in current_by_key.items() if key not in unchanged]
        extra_baseline = [item for key, item in frozen_by_key.items() if key not in unchanged]

        modified, removed, added = _pair_by_file(extra_current, extra_baseline)
        for before, after in modified:
            result["modified"].append({"group": group, "before": before, "after": after})
        for item in removed:
            result["removed"].append({"group": group, "assertion": item})
        for item in added:
            result["added"].append({"group": group, "assertion": item})
    return result


def is_drift(difference: dict) -> bool:
    """Only removals and modifications block; additions are informational."""
    return bool(difference["removed"] or difference["modified"])


def describe_assertion(item: dict) -> str:
    target = item.get("file") or item.get("command") or ""
    detail = item.get("text") or item.get("pattern") or ""
    suffix = f" {detail!r}" if detail else ""
    return f"{item.get('checker', '')} {target}{suffix}".strip()
