"""Execute the frozen probe battery against one artifact tree.

Usage:
    python experiment8/probe_runner.py <tree> <task>

Prints one JSON document on stdout:
    {"task": ..., "outcomes": {"p01": ..., ...}}          on success
    {"import_error": "<TypeName>: <message>"}             if the mutated module will not import

Outcomes are canonical JSON values; an exception is recorded as "raise:TypeName".
This script is instrument, not judge: it never reads truth files, suites, or mutants.
"""
from __future__ import annotations

import importlib
import json
import sys
import tempfile
from datetime import date
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROBES = json.loads((HERE / "probes.json").read_text(encoding="utf-8"))


def canon(value):
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (list, tuple, set, frozenset)):
        return [canon(item) for item in value]
    if isinstance(value, dict):
        return {str(key): canon(item) for key, item in value.items()}
    if hasattr(value, "__dataclass_fields__"):
        return {"__class__": type(value).__name__, **{
            key: canon(item) for key, item in vars(value).items()
        }}
    return repr(value)


def build_arg(arg):
    if isinstance(arg, dict):
        if "d" in arg:
            return Decimal(arg["d"])
        if "date" in arg:
            return date.fromisoformat(arg["date"])
        if "__rule__" in arg:
            spec = dict(arg["__rule__"])
            if isinstance(spec.get("value"), dict) and "d" in spec["value"]:
                spec["value"] = Decimal(spec["value"]["d"])
            from pricing.discounts import Rule
            return Rule(**spec)
        return {key: build_arg(item) for key, item in arg.items()}
    if isinstance(arg, list):
        return [build_arg(item) for item in arg]
    return arg


def call_outcome(module, probe: dict) -> object:
    func = getattr(module, probe["call"])
    args = [build_arg(arg) for arg in probe.get("args", [])]
    if probe.get("kind") == "csv":
        with tempfile.TemporaryDirectory(prefix="exp8-probe-") as tmp:
            source = Path(tmp) / "invoices.csv"
            source.write_text(probe["content"], encoding="utf-8", newline="")
            if probe.get("capture_dir"):
                out_dir = Path(tmp) / "out"
                func(source, out_dir)
                return canon(sorted(
                    (path.name, path.read_text(encoding="utf-8"))
                    for path in out_dir.iterdir()
                ))
            return canon(func(source))
    return canon(func(*args))


def main() -> int:
    tree = Path(sys.argv[1]).resolve()
    task = sys.argv[2]
    spec = PROBES["tasks"][task]
    sys.path.insert(0, str(tree / "src"))
    try:
        module = importlib.import_module(spec["module"])
    except Exception as exc:
        print(json.dumps({"task": task, "import_error": f"{type(exc).__name__}: {exc}"}))
        return 0
    outcomes: dict[str, object] = {}
    for probe in spec["probes"]:
        try:
            outcomes[probe["id"]] = call_outcome(module, probe)
        except Exception as exc:
            outcomes[probe["id"]] = f"raise:{type(exc).__name__}"
    print(json.dumps({"task": task, "outcomes": outcomes}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
