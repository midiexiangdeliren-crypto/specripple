"""Three-state candidate record: the decisions a change set actually made.

`impact` produces a candidate set; this module is where that set stops being a
transient terminal output. Every candidate must end in one of three states --
`changed`, `checked` (looked at, no change needed), `unconfirmed` -- so that
"nothing was done about it" is a visible state rather than a silent omission.

Only decisions are stored here. Nothing is inferred from the working tree:
a modified file does not prove an artifact was covered.
"""

from __future__ import annotations

import json
from pathlib import Path

STATE_DIR = ".specmap"
STATE_FILE = "candidates.json"
STATES = ("changed", "checked", "unconfirmed")
DEFAULT_STATE = "unconfirmed"


def state_path(project_root: Path) -> Path:
    return project_root / STATE_DIR / STATE_FILE


def empty_record() -> dict:
    return {"version": 1, "roots": [], "candidates": {}}


def load_record(project_root: Path) -> dict:
    """Load the record. A missing file is an empty record, not an error."""
    path = state_path(project_root)
    if not path.is_file():
        return empty_record()
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("version") != 1:
        raise ValueError(f"{path.as_posix()}: unsupported candidate record (expected version 1)")
    if not isinstance(data.get("candidates", {}), dict):
        raise ValueError(f"{path.as_posix()}: 'candidates' must be an object")
    record = empty_record()
    record["roots"] = [str(item) for item in data.get("roots", [])]
    for key, value in (data.get("candidates") or {}).items():
        entry = value if isinstance(value, dict) else {}
        state = str(entry.get("state", DEFAULT_STATE))
        if state not in STATES:
            raise ValueError(f"{path.as_posix()}: {key} has unknown state {state!r}")
        record["candidates"][str(key)] = {
            "state": state,
            "note": str(entry.get("note", "")),
            "at": str(entry.get("at", "")),
        }
    return record


def save_record(project_root: Path, record: dict) -> Path:
    path = state_path(project_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": 1,
        "roots": sorted(set(record.get("roots", []))),
        "candidates": {
            key: {
                "state": value["state"],
                "note": value.get("note", ""),
                "at": value.get("at", ""),
            }
            for key, value in sorted(record.get("candidates", {}).items())
        },
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def record_impact(project_root: Path, root_id: str, candidate_ids: list[str], today: str) -> dict:
    """Merge an impact set into the record, keeping every existing decision."""
    record = load_record(project_root)
    added = 0
    for candidate in candidate_ids:
        if candidate in record["candidates"]:
            continue
        record["candidates"][candidate] = {"state": DEFAULT_STATE, "note": "", "at": today}
        added += 1
    if root_id not in record["roots"]:
        record["roots"].append(root_id)
    save_record(project_root, record)
    return {"added": added, "total": len(record["candidates"]), "root": root_id}


def set_state(record: dict, artifact_id: str, state: str, note: str, today: str) -> None:
    if state not in STATES:
        raise ValueError(f"unknown state {state!r} (expected one of {', '.join(STATES)})")
    if artifact_id not in record["candidates"]:
        raise KeyError(artifact_id)
    if not note.strip():
        raise ValueError("a state change needs a note explaining it")
    record["candidates"][artifact_id] = {"state": state, "note": note.strip(), "at": today}


def coverage(record: dict, known_ids: list[str]) -> dict:
    """Split the record into covered, unconfirmed, and vanished candidates.

    `vanished` means the record names an artifact that no longer exists: the
    candidate did not get resolved, it disappeared. Dropping it silently would
    turn "I forgot" into "there was nothing to do".
    """
    known = set(known_ids)
    covered: list[str] = []
    unconfirmed: list[str] = []
    vanished: list[str] = []
    for artifact_id in sorted(record.get("candidates", {})):
        if artifact_id not in known:
            vanished.append(artifact_id)
            continue
        state = record["candidates"][artifact_id]["state"]
        if state == DEFAULT_STATE:
            unconfirmed.append(artifact_id)
        else:
            covered.append(artifact_id)
    total = len(covered) + len(unconfirmed) + len(vanished)
    return {
        "total": total,
        "covered": covered,
        "unconfirmed": unconfirmed,
        "vanished": vanished,
        "ratio": (len(covered) / total) if total else None,
    }
