"""Hidden acceptance grader for experiment 3.

Usage:  python grade3.py <run_dir> [--json]

Truth comes from docs/plans/compact-delta-2026-09-27.md. None of these
assertions appear in the base tree, so they can only be satisfied by reading
the v3 spec, not by guessing.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = Path("C:/Users/22143/.workbuddy/binaries/python/envs/exp3/Scripts/python.exe")

CASES = [
    ("90min default", "timedelta(minutes=90)", {}, "1h30"),
    ("120min default", "timedelta(minutes=120)", {}, "2h"),
    ("45min default", "timedelta(minutes=45)", {}, "45m"),
    ("30s default", "timedelta(seconds=30)", {}, "<1m"),
    ("119m59s truncation", "timedelta(minutes=119, seconds=59)", {}, "1h59"),
    ("negative is absolute", "timedelta(minutes=-90)", {}, "1h30"),
    ("90min suffix", "timedelta(minutes=90)", {"unit_suffix": True}, "1h30m"),
    ("45min suffix", "timedelta(minutes=45)", {"unit_suffix": True}, "45m"),
    ("120min suffix", "timedelta(minutes=120)", {"unit_suffix": True}, "2h"),
    ("zero", "timedelta(0)", {}, "<1m"),
    ("59m59s no hour", "timedelta(minutes=59, seconds=59)", {}, "59m"),
    ("61min zero pad", "timedelta(minutes=61)", {}, "1h01"),
]

PROBE = r'''
import datetime as dt, json, sys
from datetime import timedelta
sys.path.insert(0, {src!r})
out = {{"import_ok": False, "all_ok": False, "results": []}}
try:
    import humanize
    from humanize import compact_delta
    out["import_ok"] = True
    out["all_ok"] = "compact_delta" in getattr(humanize, "__all__", [])
except Exception as exc:
    out["import_error"] = f"{{type(exc).__name__}}: {{exc}}"
    print(json.dumps(out)); raise SystemExit(0)
for name, expr, kwargs, expected in {cases!r}:
    try:
        got = compact_delta(eval(expr), **kwargs)
        out["results"].append({{"name": name, "expected": expected, "got": got,
                              "ok": got == expected}})
    except Exception as exc:
        out["results"].append({{"name": name, "expected": expected,
                              "got": f"{{type(exc).__name__}}: {{exc}}", "ok": False}})
print(json.dumps(out))
'''


def run_probe(run_dir: Path) -> dict:
    src = run_dir / "src"
    script = PROBE.format(src=str(src), cases=CASES)
    proc = subprocess.run(
        [str(PY), "-c", script], capture_output=True, text=True, timeout=120
    )
    if proc.returncode != 0:
        return {
            "import_ok": False,
            "all_ok": False,
            "results": [],
            "import_error": (proc.stderr or proc.stdout)[-400:],
        }
    try:
        return json.loads(proc.stdout.strip().splitlines()[-1])
    except Exception:
        return {"import_ok": False, "results": [], "import_error": "unparsable probe output"}


def run_regression(run_dir: Path) -> dict:
    """Run the pristine test files (not the agent's copy) against the agent's src.

    Otherwise editing tests/ would be a free pass.
    """
    import shutil
    tmp = HERE / ".regression" / run_dir.name
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    shutil.copytree(HERE.parent / "base" / "tests", tmp / "tests")
    cmd = [
        str(PY), "-m", "pytest",
        "tests/test_number.py", "tests/test_lists.py",
        "tests/test_filesize.py", "tests/test_time.py",
        "-q", "-p", "no:cacheprovider",
    ]
    env = {"PYTHONPATH": str(run_dir / "src"), "PATH": str(PY.parent), "SYSTEMROOT": "C:/Windows"}
    try:
        proc = subprocess.run(
            cmd, cwd=str(tmp), capture_output=True, text=True, timeout=300, env=env
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "detail": "timeout"}
    tail = (proc.stdout or "").strip().splitlines()[-1:] or ["no output"]
    return {"ok": proc.returncode == 0, "detail": tail[0][:120]}


def grade(run_dir: Path) -> dict:
    probe = run_probe(run_dir)
    rows = probe.get("results", [])
    passed = sum(1 for r in rows if r.get("ok"))
    asserts = list(rows)
    asserts.append({
        "name": "importable + __all__",
        "expected": "True",
        "got": str(bool(probe.get("import_ok") and probe.get("all_ok"))),
        "ok": bool(probe.get("import_ok") and probe.get("all_ok")),
    })
    regression = run_regression(run_dir)
    asserts.append({
        "name": "no regression in core tests",
        "expected": "True",
        "got": str(regression.get("ok")),
        "ok": bool(regression.get("ok")),
        "detail": regression.get("detail", ""),
    })
    return {
        "run": run_dir.name,
        "passed": sum(1 for a in asserts if a["ok"]),
        "total": len(asserts),
        "import_error": probe.get("import_error", ""),
        "assertions": asserts,
    }


if __name__ == "__main__":
    target = Path(sys.argv[1]).resolve()
    result = grade(target)
    if "--json" in sys.argv:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"{result['run']}: {result['passed']}/{result['total']}")
        for a in result["assertions"]:
            mark = "PASS" if a["ok"] else "FAIL"
            if not a["ok"]:
                print(f"  {mark} {a['name']}: got {a['got']!r} want {a['expected']!r}")
        if result["import_error"]:
            print("  import error:", result["import_error"][:300])
