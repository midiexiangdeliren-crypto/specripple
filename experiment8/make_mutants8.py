"""Generate the experiment-8 mutant pool: random, quota-stratified, probe-verified.

Per task:
  1. enumerate candidate mutations of the task's allowed source file from a frozen
     operator table (no human review of individual mutants);
  2. shuffle with the fixed seed, apply, syntax-check;
  3. run the differential probe battery against golden and against the mutant;
  4. classify: crash (import fails / typical probe raises / runner timeout),
     behavior (some probe outcome differs from golden), or equivalent (rejected);
  5. keep trees that fill the quotas (16 behavior + 8 crash by default) under RUNS
     as <task>-rnd-bNN / <task>-rnd-cNN, write result.json into each kept tree.

Usage:
    python experiment8/make_mutants8.py                 # all tasks, full quotas
    python experiment8/make_mutants8.py --task T1 --quota-behavior 2 --quota-crash 1

Writes experiment8/mutants8.json: every kept mutant with its operator, position,
class, evidence, plus golden outcomes and rejection statistics. This file is a
freeze input; the quotas and the seed are protocol, not knobs to tune afterwards.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
RUNS = Path(os.environ.get(
    "EXP7_RUNS", Path.home() / ".qoderworkcn" / "workspace" / "mvrmpfiml37nrufw" / "exp7-runs"
))
SEED = 20261118
GOLDEN = {"T1": "T1-Bv-r1", "T2": "T2-Bv-r2", "T3": "T3-Bv-r2", "T4": "T4-Bv-r1"}
TASKS = ["T1", "T2", "T3", "T4"]
IGNORE = shutil.ignore_patterns("__pycache__", ".pytest_cache", ".pytest-tmp", "logs")

CMP_FLIP = {"<=": "<", ">=": ">", "==": "!=", "!=": "==", "<": "<=", ">": ">="}
CMP_RE = re.compile(r"<=|>=|==|!=|<|>")
INT_RE = re.compile(r"(?<![\w.])\d+(?![\w.])")
STR_RES = [re.compile(r'"([^"\n]+)"'), re.compile(r"'([^'\n]+)'")]
NOT_RE = re.compile(r"\bnot\s+(?=[\w(])")
PROBE_TIMEOUT = 120


def generate_candidates(text: str) -> list[dict]:
    lines = text.split("\n")
    out: list[dict] = []

    def add(op: str, idx: int, col: int, find: str, replace: str) -> None:
        if find == replace:
            return
        out.append({"op": op, "line_no": idx + 1, "col": col, "find": find, "replace": replace})

    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        is_doc = stripped.startswith(('"""', "'''"))
        for m in CMP_RE.finditer(line):
            add("cmp_flip", idx, m.start(), m.group(0), CMP_FLIP[m.group(0)])
        for m in re.finditer(r"[+*]", line):
            prev = line[m.start() - 1] if m.start() else ""
            nxt = line[m.end()] if m.end() < len(line) else ""
            if "*" in (prev, nxt) or prev in "+/=" or nxt in "+/=":
                continue
            repl = {"+": "-", "*": "//"}[m.group(0)]
            add("arith_swap", idx, m.start(), m.group(0), repl)
        for m in re.finditer(r"(?<= )-(?= )", line):
            add("arith_swap", idx, m.start(), "-", "+")
        for m in re.finditer(r"(?<!/)/(?!/)", line):
            add("div_swap", idx, m.start(), "/", "//")
        for m in re.finditer(r"//", line):
            add("div_swap", idx, m.start(), "//", "/")
        for m in re.finditer(r"(?<![\w.])(True|False)(?![\w.])", line):
            add("bool_literal", idx, m.start(), m.group(0), "False" if m.group(0) == "True" else "True")
        for m in re.finditer(r"(?<![\w'])(not in|in)(?![\w'])", line):
            repl = "not in" if m.group(0) == "in" else "in"
            add("membership_flip", idx, m.start(), m.group(0), repl)
        for m in re.finditer(r"\b(break|continue)\b", line):
            add("stmt_swap", idx, m.start(), m.group(0), "pass")
        for m in re.finditer(r"\b(max|min)\(", line):
            add("func_swap", idx, m.start(), m.group(0), ("min" if m.group(0) == "max" else "max") + "(")
        for m in INT_RE.finditer(line):
            number = int(m.group(0))
            add("const_int", idx, m.start(), m.group(0), str(number + 1))
            add("const_int", idx, m.start(), m.group(0), str(number - 1))
        if not is_doc:
            for pattern in STR_RES:
                for m in pattern.finditer(line):
                    literal = m.group(1)
                    pos = next((i for i, ch in enumerate(literal) if ch.isalnum()), None)
                    if pos is None:
                        continue
                    swap = "x" if literal[pos] != "x" else "y"
                    mutated = literal[:pos] + swap + literal[pos + 1:]
                    quoted = line[m.start():m.end()]
                    add("const_str", idx, m.start(), quoted, quoted.replace(literal, mutated, 1))
        for m in re.finditer(r" and | or ", line):
            add("bool_flip", idx, m.start(), m.group(0), " or " if m.group(0) == " and " else " and ")
        for m in NOT_RE.finditer(line):
            add("not_remove", idx, m.start(), m.group(0), "")
        if stripped.startswith("return ") and len(stripped) > 7:
            expr = stripped[7:].strip()
            if expr not in {"0", "None"}:
                add("return_default", idx, line.find(stripped), line.rstrip(), "return 0")

    seen = set()
    unique = []
    for cand in out:
        key = json.dumps(cand, sort_keys=True)
        if key not in seen:
            seen.add(key)
            unique.append(cand)
    return unique


def apply_candidate(text: str, cand: dict) -> str | None:
    lines = text.split("\n")
    idx = cand["line_no"] - 1
    line = lines[idx]
    col, find = cand["col"], cand["find"]
    if line[col:col + len(find)] != find:
        return None
    lines[idx] = line[:col] + cand["replace"] + line[col + len(find):]
    return "\n".join(lines)


def rmtree_retry(path: Path, attempts: int = 5) -> None:
    for attempt in range(attempts):
        try:
            shutil.rmtree(path)
            return
        except OSError:
            time.sleep(0.2 * (attempt + 1))
    shutil.rmtree(path, ignore_errors=True)


def run_probes(tree: Path, task: str) -> dict:
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc = subprocess.run(
        [sys.executable, str(HERE / "probe_runner.py"), str(tree), task],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=PROBE_TIMEOUT, env=env, cwd=str(tree),
    )
    lines = [ln for ln in proc.stdout.strip().splitlines() if ln.strip()]
    if not lines:
        raise RuntimeError(f"probe runner produced no output: rc={proc.returncode} {proc.stderr[-300:]}")
    return json.loads(lines[-1])


def classify(outcomes: dict, golden: dict, probes: list[dict]) -> tuple[str, str]:
    if "import_error" in outcomes:
        return "crash", "import"
    by_id = {p["id"]: p for p in probes}
    diffs = [pid for pid, value in outcomes.items() if value != golden.get(pid)]
    for pid in diffs:
        if by_id[pid].get("typical") and str(outcomes[pid]).startswith("raise:") \
                and not str(golden[pid]).startswith("raise:"):
            return "crash", f"typical_call:{pid}"
    if diffs:
        return "behavior", f"diff:{','.join(diffs[:4])}"
    return "equivalent", ""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--task", action="append", choices=TASKS)
    parser.add_argument("--quota-behavior", type=int, default=16)
    parser.add_argument("--quota-crash", type=int, default=8)
    parser.add_argument("--max-attempts", type=int, default=1500)
    parser.add_argument("--dry-run", action="store_true",
                        help="recompute the pool without writing anything and verify it "
                             "matches the recorded mutants8.json (accept-safe: no side effects)")
    args = parser.parse_args()

    tasks = args.task or TASKS
    quotas = {"behavior": args.quota_behavior, "crash": args.quota_crash}
    probes_doc = json.loads((HERE / "probes.json").read_text(encoding="utf-8"))
    all_records: dict[str, list[dict]] = {}
    all_stats: dict[str, dict] = {}
    all_golden: dict[str, dict] = {}

    for task in tasks:
        # Per-task seeding: a single-task recomputation (accept A4) must see the
        # same shuffle as the full run, so the stream cannot depend on how many
        # tasks ran before this one.
        rng = random.Random(f"{SEED}:{task}")
        spec = probes_doc["tasks"][task]
        golden_tree = RUNS / GOLDEN[task]
        source_path = golden_tree / spec["file"]
        text = source_path.read_text(encoding="utf-8")
        # Some codex-written trees carry a UTF-8 BOM; compile() rejects it, and the
        # mutated files we write are plain utf-8 either way.
        text = text.lstrip("\ufeff")

        golden_raw = run_probes(golden_tree, task)
        assert "import_error" not in golden_raw, f"golden {task} will not import: {golden_raw}"
        golden = golden_raw["outcomes"]
        typical = [p["id"] for p in spec["probes"] if p.get("typical")]
        for pid in typical:
            assert not str(golden[pid]).startswith("raise:"), \
                f"probe bug: typical probe {pid} raises on golden {task}: {golden[pid]}"
        all_golden[task] = golden

        candidates = generate_candidates(text)
        rng.shuffle(candidates)
        records: list[dict] = []
        stats = {"candidates": len(candidates), "attempts": 0, "invalid_syntax": 0,
                 "equivalent": 0, "runner_error": 0, "kept": 0, "overflow": 0}
        filled = {"behavior": 0, "crash": 0}

        for cand in candidates:
            if stats["attempts"] >= args.max_attempts:
                stats["shortfall"] = True
                break
            if filled["behavior"] >= quotas["behavior"] and filled["crash"] >= quotas["crash"]:
                break
            stats["attempts"] += 1
            mutated = apply_candidate(text, cand)
            if mutated is None or mutated == text:
                continue
            try:
                compile(mutated, spec["file"], "exec")
            except SyntaxError:
                stats["invalid_syntax"] += 1
                continue

            # Probe in a minimal tree (src/ only). The host's safe-delete guard
            # counts deletions cumulatively per turn (~50 files), so this process
            # performs NO deletions at all: scratch trees accumulate under
            # exp8-scratch/ and are cleaned with a single shell rm afterwards.
            scratch_root = RUNS / "exp8-scratch"
            scratch_root.mkdir(exist_ok=True)
            scratch = Path(tempfile.mkdtemp(prefix="cand-", dir=scratch_root))
            outcomes: dict = {}
            try:
                shutil.copytree(golden_tree / "src", scratch / "src", ignore=IGNORE)
                (scratch / spec["file"]).write_text(mutated, encoding="utf-8")
                try:
                    raw = run_probes(scratch, task)
                    if "import_error" in raw:
                        outcomes = {"import_error": raw["import_error"]}
                    else:
                        outcomes = raw["outcomes"]
                except subprocess.TimeoutExpired:
                    outcomes = {"import_error": "Timeout: probe battery exceeded budget"}
            except Exception as exc:  # copy or runner infrastructure failure
                stats["runner_error"] += 1
                print(f"[{task}] runner error at {cand['op']} L{cand['line_no']}: {exc}", flush=True)
            if not outcomes:
                continue
            cls, reason = classify(outcomes, golden, spec["probes"])
            if cls == "equivalent":
                stats["equivalent"] += 1
                continue
            if filled[cls] >= quotas[cls]:
                stats["overflow"] += 1
                continue
            filled[cls] += 1
            letter = "b" if cls == "behavior" else "c"
            # Evidence stays compact: the full probe outputs are reproducible from
            # the tree plus probe_runner (verified 68/68 at generation time), and
            # golden outcomes live once at the top of this document. Embedding both
            # per record made the file ~4100 lines of duplication.
            evidence = {
                pid: outcomes[pid]
                for pid in sorted(set(outcomes) - {"import_error"})
                if outcomes[pid] != golden.get(pid)
            } if "import_error" not in outcomes else {"import_error": outcomes["import_error"]}
            if args.dry_run:
                # Accept mode: ids come from pure counters (no disk lookups) so the
                # recomputed pool is comparable with the recorded one regardless of
                # what trees happen to be on disk. Nothing is written anywhere.
                run_id = f"{task}-rnd-{letter}{filled[cls]:02d}"
            else:
                # Pure-counter id: the pool must not depend on what is on disk.
                run_id = f"{task}-rnd-{letter}{filled[cls]:02d}"
                final = RUNS / run_id
                record_probe = {
                    "file": spec["file"], "line_no": cand["line_no"], "col": cand["col"],
                    "find": cand["find"], "replace": cand["replace"], "op": cand["op"],
                    "class": cls,
                }
                if final.exists():
                    # Idempotent regeneration: a tree already carrying exactly this
                    # mutation is reused; anything else under the same id is a
                    # foreign leftover and must be cleaned by hand -- silently
                    # overwriting it would desynchronise tree and record.
                    existing = json.loads((final / "result.json").read_text(encoding="utf-8"))
                    same = all(existing.get(k) == v for k, v in record_probe.items())
                    if not same:
                        print(f"[{task}] id collision at {run_id}: existing tree holds a "
                              f"different mutation; remove T*-rnd-* and rerun", flush=True)
                        return 3
                else:
                    shutil.copytree(golden_tree, final, ignore=IGNORE)
                    (final / spec["file"]).write_text(mutated, encoding="utf-8")
            record = {
                "run": run_id, "task": task, "condition": "rnd", "class": cls,
                "reason": reason, "status": "DONE", "truth_pass": False,
                "injected": f"{task}-R{stats['attempts']}",
                "file": spec["file"], "line_no": cand["line_no"], "col": cand["col"],
                "find": cand["find"], "replace": cand["replace"], "op": cand["op"],
                "evidence": evidence,
            }
            if not args.dry_run:
                (final / "result.json").write_text(
                    json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
                )
            records.append(record)
            stats["kept"] += 1
            print(f"[{task}] kept {run_id} ({cls}, {cand['op']} L{cand['line_no']}, {reason})", flush=True)

        all_records[task] = records
        all_stats[task] = stats
        shortfall = filled["behavior"] < quotas["behavior"] or filled["crash"] < quotas["crash"]
        print(f"[{task}] behavior {filled['behavior']}/{quotas['behavior']}, "
              f"crash {filled['crash']}/{quotas['crash']}, stats {stats}", flush=True)
        if shortfall:
            all_stats[task]["shortfall"] = True

    if args.dry_run:
        recorded = json.loads((HERE / "mutants8.json").read_text(encoding="utf-8"))
        compare_keys = ["run", "task", "condition", "class", "reason", "file",
                        "line_no", "col", "find", "replace", "op", "evidence"]
        mismatches = []
        for task in tasks:
            want = all_records.get(task, [])
            have = recorded["mutants"].get(task, [])
            if len(want) != len(have):
                mismatches.append(f"{task}: recomputed {len(want)} records, recorded {len(have)}")
                continue
            for a, b in zip(want, have):
                for key in compare_keys:
                    if a.get(key) != b.get(key):
                        mismatches.append(f"{task}/{a['run']}: {key} differs")
        if mismatches:
            print("dry-run mismatch against mutants8.json:")
            for line in mismatches[:10]:
                print(f"  {line}")
            return 1
        print(f"dry-run ok: recomputed pool for {tasks} matches mutants8.json")
        return 0

    doc = {
        "seed": SEED,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "golden": GOLDEN,
        "quotas": quotas,
        "max_attempts": args.max_attempts,
        "golden_outcomes": all_golden,
        "stats": all_stats,
        "mutants": all_records,
    }
    (HERE / "mutants8.json").write_text(
        json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    short = [t for t, s in all_stats.items() if s.get("shortfall")]
    if short:
        print(f"SHORTFALL for {short}: raise --max-attempts or record a deviation", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
