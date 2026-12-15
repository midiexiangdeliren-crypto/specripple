"""Compare Spec Kit change analysis with and without computed Specripple impact."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import runpy
import shutil
import tempfile

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
WORK = Path.home() / "WorkBuddy" / "speckit-impact-exp16"
old = runpy.run_path(str(HERE.parent / "补充实验-Spec Kit首次开发验收" / "run.py"))
load, save, invoke, review_pytest, run_command = (
    old[key] for key in ("load", "save", "invoke", "pytest_score", "run_command"))
invoke.__globals__.update(WORK=WORK, RESULTS=RESULTS)
FIXTURES = load(HERE / "fixtures.json")
FEATURE, SCAFFOLD, PRODUCT, RULES = (old[key] for key in ("FEATURE", "SCAFFOLD", "PRODUCT", "RULES"))
PAIRS = [(task, arm) for task in FIXTURES for arm in ("A", "B")]
GRAPH = (
    ("REQ-001", "req", "Service behavior", []),
    ("REQ-002", "req", "Related settings and messages", ["REQ-001"]),
    ("TASK-001", "task", "Related documentation and examples", ["REQ-002"]),
    ("TASK-002", "task", "Service tests", ["REQ-001"]),
)
RESPONSE = re.compile(r"IMPACT_FILES\s*:\s*(\[[^\n]*\])")


def write(root: Path, name: str | Path, content: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def graph_entry(artifact_id: str, kind: str, title: str, dependencies: list, sources: list) -> str:
    fields = {"id": artifact_id, "type": kind, "title": title, "status": "active",
              "depends_on": dependencies, "sources": sources}
    frontmatter = "\n".join(f"{key}: {json.dumps(value)}" for key, value in fields.items())
    return f"---\n{frontmatter}\n---\n\n# {title}\n\nReview this entry when its dependencies change.\n"


def prepare() -> None:
    lock = RESULTS / "frozen.json"
    hashes = {name: fingerprint(HERE / name)
              for name in ("fixtures.json", "reviewer_checks.py", "PROTOCOL.md", "run.py")}
    if lock.is_file():
        if load(lock)["hashes"] != hashes:
            raise RuntimeError("Frozen protocol or fixture changed")
        return
    save(lock, {"hashes": hashes, "model": old["HELPER"]["MODEL"], "spec_kit_commit": old["HELPER"]["COMMIT"]})
    for task, fixture in FIXTURES.items():
        for arm in ("A", "B"):
            tree = WORK / f"{task}-{arm}"
            tree.mkdir(parents=True)
            for name in (".agents", ".specify"):
                shutil.copytree(SCAFFOLD / name, tree / name)
            save(tree / ".specify/feature.json", {"feature_directory": FEATURE.as_posix()})
            write(tree, "BRIEF.md", fixture["brief"] + "\n")
            write(tree, FEATURE / "spec.md", "# Change specification\n\n"
                  f"**FR-001:** {fixture['brief']}\n\n**SC-001:** Existing unrelated rules continue to apply.\n")
            write(tree, FEATURE / "plan.md", "# Plan\n\nUpdate behavior and its published representations. "
                  "Check consistency across consumers and keep unrelated rules intact.\n")
            write(tree, FEATURE / "tasks.md", "# Tasks\n\n- [ ] T001 Identify affected files for FR-001.\n"
                  "- [ ] T002 Apply FR-001 and update affected test expectations.\n"
                  "- [ ] T003 Verify changed and existing behavior for SC-001.\n")
            for path, original, _, _ in fixture["files"]:
                write(tree, path, original)
            for artifact_id, kind, title, deps in GRAPH:
                paths = [path for path, _, _, tag in fixture["files"] if tag == artifact_id]
                write(tree, f"artifacts/{artifact_id}.md", graph_entry(artifact_id, kind, title, deps, paths))
            if arm == "A":
                baseline = review_pytest(tree, ["tests"])
                if baseline["returncode"] != 0:
                    raise RuntimeError(f"{task}: broken starting tests")
                save(RESULTS / "baseline" / f"{task}.json", baseline)
            else:
                proc = run_command(tree, [str(PRODUCT), "impact", "REQ-001", "--record", "--json"])
                if proc["returncode"] != 0:
                    raise RuntimeError(f"{task}: Specripple failed: {proc}")
                save(RESULTS / "impact" / f"{task}.json", json.loads(proc["stdout"]))
                shutil.copy2(tree / ".specmap/candidates.json", RESULTS / "impact" / f"{task}-candidates.json")


def impacted(log: dict) -> tuple[list[str], bool]:
    matches = RESPONSE.findall(log.get("text", ""))
    if not matches:
        return [], False
    values = json.loads(matches[-1])
    if not isinstance(values, list) or any(not isinstance(path, str) for path in values):
        return [], False
    return sorted({path.strip().replace("\\", "/").removeprefix("./") for path in values}), True


def work(pair: tuple[str, str]) -> None:
    task, arm = pair
    run_id = f"{task}-{arm}"
    tree = WORK / run_id
    analysis = (RULES + "Follow official speckit-analyze. Read BRIEF.md and the feature spec, plan, and tasks. "
                "Extend the read-only analysis to the full repository to identify all existing files whose contents "
                "must change to satisfy the request, including code, config, tests and published docs or examples. "
                "The artifacts/ directory has optional dependency notes; use it as evidence as needed. "
                "Do not edit files. Classify any review-only candidates separately. End your response with "
                'one line IMPACT_FILES: ["relative/file", "another/file"] (valid single-line JSON with files to edit). '
                "Exclude workflow files, reports and task progress files from IMPACT_FILES.")
    if arm == "B":
        candidate_report = load(RESULTS / "impact" / f"{task}.json")
        analysis += ("\nThe actual output from Specripple impact REQ-001 --record --json follows. "
                     "A candidate can be irrelevant, and undeclared files can be affected. "
                     "Check the contents before deciding.\n" + json.dumps(candidate_report, ensure_ascii=False))
    analyze = invoke(run_id, "analyze", analysis, turns=22, timeout=200)
    paths, parsed = impacted(analyze)
    save(RESULTS / "analysis" / f"{run_id}.json", {"paths": paths, "parsed": parsed, "state": analyze["status"]})
    implement = (RULES + "Follow official speckit-implement for the change in BRIEF.md. "
                 "Read the project and maintain existing behavior outside this change. "
                 "Use the previous impact analysis as input and investigate further if necessary. "
                 "Update implementation, configuration, published documentation, examples and existing tests as applicable. "
                 "Do not change the requirement, plan, dependency metadata or test command. You may tick tasks.md. "
                 "The runner executes pytest externally. End with STATUS: DONE or STATUS: BLOCKED.\n"
                 "Previous impact analysis:\n" + analyze.get("text", "")[-8500:])
    invoke(run_id, "implement", implement, turns=24, timeout=200)


def audit() -> None:
    for name, expected in load(RESULTS / "frozen.json")["hashes"].items():
        if fingerprint(HERE / name) != expected:
            raise RuntimeError(f"Frozen file changed: {name}")
    rows = []
    for task, arm in PAIRS:
        fixture = FIXTURES[task]
        run_id = f"{task}-{arm}"
        tree = WORK / run_id
        out = RESULTS / "submissions" / run_id
        required = {path for path, _, target, _ in fixture["files"] if target is not None}
        report = load(RESULTS / "analysis" / f"{run_id}.json")
        found = set(report["paths"])
        verified, changed_unrelated = [], []
        for path, original, target, _ in fixture["files"]:
            file = tree / path
            content = file.read_text(encoding="utf-8") if file.is_file() else ""
            if file.is_file():
                write(out, path, content)
            if target is not None and re.search(target, content):
                verified.append(path)
            if target is None and content != original:
                changed_unrelated.append(path)
        smoke = review_pytest(tree, ["tests"])
        with tempfile.TemporaryDirectory(prefix="speckit-impact-reviewer-") as temp:
            independent = Path(temp) / "test_oracle.py"
            shutil.copy2(HERE / "reviewer_checks.py", independent)
            behavior = review_pytest(tree, [str(independent), "-k", f"test_{task}_behavior"])
        execution = load(RESULTS / "cli" / run_id / "implement.json")
        row = {"task": task, "arm": arm, "analysis_state": report["state"], "parsed": report["parsed"],
               "implementation_state": execution["status"], "total": len(required),
               "identified": sorted(found & required), "analysis_misses": sorted(required - found),
               "analysis_extra": sorted(found - required), "verified": sorted(verified),
               "implementation_misses": sorted(required - set(verified)), "unrelated_edits": changed_unrelated,
               "pytest": smoke, "independent_behavior": behavior}
        rows.append(row)
        print(run_id, f"identified={len(row['identified'])}/{row['total']}",
              f"verified={len(verified)}/{row['total']}", f"pytest={smoke['returncode']}", flush=True)
    save(RESULTS / "scores.json", rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("run", "audit"))
    args = parser.parse_args()
    if args.action == "run":
        prepare()
        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(work, PAIRS))
    audit()


if __name__ == "__main__":
    main()
