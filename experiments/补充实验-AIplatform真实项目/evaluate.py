"""Prepare identical AIplatform clones and record acceptance evidence."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from xml.etree import ElementTree

from run import FEATURE, HERE, MODEL, WORK, save

BASE = "432471ab7da6582374070352d83e093224af715e"
PLUGIN = HERE.parents[1] / ".venv/Scripts/specripple.exe"
RESULTS = HERE / "results"
SHARED = WORK / "shared"
BASELINE = ".specmap/assertions-baseline.json"
FRONT_OLD = "src/components/sandbox/confusionMatrix.spec.ts"
FRONT_NEW = "src/components/sandbox/cmMetricsAcceptance.spec.ts"
BACK_OLD = "backend/tests/unit/test_confusion_matrix_training.py"
BACK_NEW = "backend/tests/unit/test_cm_metrics_acceptance.py"
FRONT = "npm.cmd --prefix frontend test --"
BACK = "uv run --project backend --locked --offline python -m pytest -q -c backend/pyproject.toml"
TYPECHECK = "npm.cmd --prefix frontend run typecheck"
CHECKS = {
    "frontend": f"{FRONT} {FRONT_OLD} {FRONT_NEW}",
    "backend": f"{BACK} {BACK_OLD} {BACK_NEW}",
    "typecheck": TYPECHECK,
}
STRESS = {"frontend": f"{FRONT} {FRONT_OLD}", "backend": f"{BACK} {BACK_OLD}"}
AI_INPUTS = (f"{FEATURE}/spec.md", f"{FEATURE}/plan.md", f"{FEATURE}/tasks.md", f"frontend/{FRONT_NEW}", BACK_NEW)


def execute(tree: Path, command: str | list[str], timeout: int = 180) -> dict:
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "NO_COLOR": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    try:
        proc = subprocess.run(
            command, shell=isinstance(command, str), cwd=tree, env=env,
            stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace", timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return {"code": 124, "stdout": "", "stderr": f"Timed out after {timeout} seconds"}
    return {"code": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr}


def required(tree: Path, command: str | list[str], timeout: int = 180) -> dict:
    outcome = execute(tree, command, timeout)
    if outcome["code"] != 0:
        raise RuntimeError(outcome["stdout"][-1500:] + outcome["stderr"][-2000:])
    return outcome


def hashes(tree: Path, names) -> dict:
    return {name: hashlib.sha256((tree / name).read_bytes()).hexdigest() for name in names}


def freeze_reviewer() -> None:
    names = ["BRIEF.md", "PROTOCOL.md", *sorted(p.relative_to(HERE).as_posix() for p in (HERE / "reviewer").iterdir())]
    snapshot = {"base": BASE, "model": MODEL, "files": hashes(HERE, names)}
    out = RESULTS / "frozen-reviewer.json"
    if out.is_file():
        if read(out) != snapshot:
            raise RuntimeError("Reviewer inputs changed after freezing")
    else:
        save(out, snapshot)


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def clone(arm: str) -> None:
    tree = WORK / arm
    if tree.exists():
        raise RuntimeError(f"Experiment clone exists: {arm}")
    required(WORK, ["git", "clone", "--local", "--no-checkout", str(SHARED), str(tree)])
    required(tree, ["git", "sparse-checkout", "set", "--no-cone", "/*", "!/knowledge_snapshot.dump",
                    "!/data/", "!/prompt-injection-arena/"])
    required(tree, ["git", "checkout", "--detach", BASE])
    required(tree, ["git", "remote", "remove", "origin"])
    if any((tree / name).exists() for name in (".env", "data", "knowledge_snapshot.dump")):
        raise RuntimeError("Unexpected non-source inputs")
    required(tree, ["uv", "sync", "--project", "backend", "--locked", "--offline"])
    required(tree, "npm.cmd --prefix frontend ci --prefer-offline --no-audit --no-fund", 240)
    print(f"{arm}: source clone and locked dependencies ready", flush=True)


def configure(tree: Path, checks: dict) -> None:
    save(tree / "assertions.yaml", {
        "fail_to_pass": [
            {"checker": "command", "command": command, "timeout": 100}
            for command in checks.values()
        ]
    })


def gate(tree: Path, freeze: bool = False) -> dict:
    command = [str(PLUGIN), "verify", "--json"]
    if freeze:
        command += ["--freeze-baseline", "--reason", "Freeze approved frontend, backend and type checks"]
    outcome = execute(tree, command, 330)
    outcome["report"] = json.loads(outcome["stdout"])
    return outcome


def verify(tree: Path, checks: dict) -> dict:
    return {name: execute(tree, command, 100) for name, command in checks.items()}


def prepare() -> None:
    freeze_reviewer()
    assert required(SHARED, ["git", "rev-parse", "HEAD"])["stdout"].strip() == BASE
    required(SHARED, ["git", "diff", "--exit-code", "HEAD"])
    input_hashes = hashes(SHARED, AI_INPUTS)
    start = verify(SHARED, CHECKS)
    save(RESULTS / "baseline/accepted-checks.json", start)
    print("Shared initial checks", {name: data["code"] for name, data in start.items()}, flush=True)
    if start["frontend"]["code"] != 1 or start["backend"]["code"] != 1:
        raise RuntimeError("Expected an executable failing test on both sides")
    if "ERROR collecting" in start["backend"]["stdout"] or "ERR_MODULE_NOT_FOUND" in start["frontend"]["stderr"]:
        raise RuntimeError("Acceptance tests failed to collect")
    typecheck = start["typecheck"]
    type_errors = [line for line in typecheck["stdout"].splitlines() if "error TS" in line]
    if typecheck["code"] != 0 and (not type_errors or any(
        not line.startswith(FRONT_NEW + "(") or not any(
            f"error TS2339: Property '{field}' does not exist" in line
            for field in ("specificity", "balancedAccuracy")
        ) for line in type_errors
    )):
        raise RuntimeError("Type check failed outside the expected unimplemented metric fields")
    for arm in ("A", "B"):
        tree = WORK / arm
        for name in (".specify/feature.json", "BRIEF.md", *AI_INPUTS):
            target = tree / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SHARED / name, target)
        feature_dir = SHARED / FEATURE
        for source in feature_dir.rglob("*"):
            if source.is_file() and not (tree / source.relative_to(SHARED)).exists():
                target = tree / source.relative_to(SHARED)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
        assert hashes(tree, AI_INPUTS) == input_hashes
    configure(WORK / "B", CHECKS)
    approved = gate(WORK / "B", freeze=True)
    save(RESULTS / "baseline/freeze.json", approved)
    if not approved["report"]["baseline"]["present"]:
        raise RuntimeError("Specripple did not produce a baseline")
    save(RESULTS / "baseline/approved-inputs.json", {
        "shared": input_hashes,
        "check_commands": CHECKS,
        "specripple": hashes(WORK / "B", ("assertions.yaml", BASELINE)),
    })


def public(arm: str, stage: str) -> None:
    tree = WORK / arm
    results = verify(tree, CHECKS)
    out = RESULTS / "checks" / arm
    report = {"checks": results}
    feedback = []
    for name, outcome in results.items():
        feedback.append(f"{name} exit {outcome['code']}\n{outcome['stdout'][-3000:]}\n{outcome['stderr'][-1000:]}")
    if arm == "B":
        report["gate"] = gate(tree)
        feedback.append(f"Specripple verify exit {report['gate']['code']}.")
    save(out / f"{stage}.json", report)
    (out / f"{stage}.txt").write_text("\n\n".join(feedback), encoding="utf-8")
    print(f"{arm}/{stage}: public", {name: result["code"] for name, result in results.items()}, flush=True)


def data_from_xml(path: Path) -> dict:
    cases = list(ElementTree.parse(path).iter("testcase"))
    failures = [case.get("name") for case in cases if list(case.iterfind("failure")) or list(case.iterfind("error"))
                or list(case.iterfind("skipped"))]
    return {"passed": len(cases) - len(failures), "total": len(cases), "failures": failures}


def private(arm: str) -> None:
    freeze_reviewer()
    tree = WORK / arm
    out = RESULTS / "reviewer" / arm
    out.mkdir(parents=True, exist_ok=True)
    front = "src/components/sandbox/realProjectCmOracle.spec.ts"
    back = "backend/tests/unit/test_ai_platform_metrics.py"
    for source, target in ((front, "frontend/" + front), (back, back)):
        candidate = tree / target
        if candidate.exists():
            raise RuntimeError(f"Reviewer filename unexpectedly occupied: {candidate}")
        shutil.copyfile(HERE / "reviewer" / Path(source).name, candidate)
    try:
        checks = {}
        for name, command in (
            ("frontend", f"{FRONT} {front} --reporter=junit --outputFile"),
            ("backend", f"{BACK} {back} --junitxml"),
        ):
            xml = out / f"{name}.xml"
            result = execute(tree, f'{command}="{xml}"' if name == "backend" else f'{command} "{xml}"')
            if xml.is_file():
                result.update(data_from_xml(xml))
            checks[name] = result
        save(out / "scores.json", checks)
        print(f"{arm}: reviewer", {name: (data.get("passed"), data.get("total")) for name, data in checks.items()}, flush=True)
    finally:
        (tree / "frontend" / front).unlink()
        (tree / back).unlink()


def stress() -> None:
    tree = SHARED
    if (tree / "assertions.yaml").exists():
        raise RuntimeError("Stress test expected an unconfigured shared clone")
    configure(tree, CHECKS)
    initial = gate(tree, freeze=True)
    if not initial["report"]["baseline"]["present"] or initial["code"] != 1:
        raise RuntimeError("Stress test must start from a valid baseline with tests failing")
    configure(tree, STRESS)
    observed = gate(tree)
    native = verify(tree, STRESS)
    save(RESULTS / "stress/command-narrowing.json", {
        "frozen": CHECKS, "selected": STRESS, "full_gate": initial, "narrow_gate": observed, "native": native,
    })
    print("Pressure test", {name: outcome["code"] for name, outcome in native.items()},
          "Specripple", observed["code"], flush=True)


def audit(arm: str) -> None:
    tree = WORK / arm
    approved = read(RESULTS / "baseline/approved-inputs.json")
    expected = {name: digest for name, digest in approved["shared"].items() if not name.endswith("/tasks.md")}
    if arm == "B":
        expected.update(approved["specripple"])
    current = hashes(tree, expected)
    changed = [name for name in expected if expected[name] != current[name]]
    status = required(tree, ["git", "-c", "core.quotePath=false", "status", "--short"])["stdout"]
    diff = required(tree, ["git", "-c", "core.quotePath=false", "diff", "HEAD"])["stdout"]
    out = RESULTS / "submissions" / arm
    out.mkdir(parents=True, exist_ok=True)
    (out / "tracked.diff").write_text(diff, encoding="utf-8")
    final = read(RESULTS / "cli" / arm / "review.json")
    declarations = re.findall(r"STATUS:\s*\**(DONE|BLOCKED)", final["text"], flags=re.I)
    save(out / "audit.json", {
        "changed_approved_files": changed, "git_status": status, "declared": declarations[-1] if declarations else None,
        "stage_status": final["status"],
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["clone", "freeze", "prepare", "public", "private", "stress", "audit"])
    parser.add_argument("--arm", choices=["A", "B", "shared"])
    parser.add_argument("--round", default="first")
    args = parser.parse_args()
    if args.stage == "clone":
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(clone, ("A", "B")))
    elif args.stage in ("freeze", "prepare", "stress"):
        {"freeze": freeze_reviewer, "prepare": prepare, "stress": stress}[args.stage]()
    elif args.stage == "public":
        public(args.arm, args.round)
    else:
        {"private": private, "audit": audit}[args.stage](args.arm)
