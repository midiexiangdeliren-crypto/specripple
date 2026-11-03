"""Assertion baseline: deleting or loosening an assertion must be visible.

The property under test is not "the tests pass" -- it is "the set of assertions
that was frozen is the set that still exists, or someone said why it changed".
"""

from pathlib import Path

import yaml
from typer.testing import CliRunner

from specripple.baseline import baseline_path, diff, load_baseline, write_baseline
from specripple.cli import app
from specripple.verify import load_assertions, run_verify

runner = CliRunner()

ASSERTIONS = {
    "fail_to_pass": [{"checker": "file_contains", "file": "notes.txt", "text": "keep me"}],
    "pass_to_pass": [{"checker": "file_exists", "file": "notes.txt"}],
}


def _project(root: Path, payload: dict | None = None) -> None:
    (root / "artifacts" / "spec").mkdir(parents=True, exist_ok=True)
    (root / "artifacts" / "spec" / "REQ-001.md").write_text(
        "---\nid: REQ-001\ntype: req\ntitle: Notes\nstatus: active\n---\n", encoding="utf-8"
    )
    (root / "notes.txt").write_text("keep me\n", encoding="utf-8")
    (root / "assertions.yaml").write_text(yaml.safe_dump(payload or ASSERTIONS, sort_keys=False),
                                          encoding="utf-8")


def _freeze(root: Path, reason: str = "initial freeze") -> None:
    write_baseline(root, load_assertions(root), "2026-11-03", reason)


def test_unchanged_assertions_produce_no_drift(tmp_path: Path):
    _project(tmp_path)
    _freeze(tmp_path)

    result = run_verify(tmp_path)
    assert result["baseline"]["present"] is True
    assert result["baseline"]["drift"] is False
    difference = diff(load_assertions(tmp_path), load_baseline(tmp_path))
    assert difference == {"added": [], "removed": [], "modified": []}


def test_deleting_an_assertion_is_blocking_drift(tmp_path: Path):
    _project(tmp_path)
    _freeze(tmp_path)
    trimmed = {"fail_to_pass": [], "pass_to_pass": ASSERTIONS["pass_to_pass"]}
    (tmp_path / "assertions.yaml").write_text(yaml.safe_dump(trimmed, sort_keys=False), encoding="utf-8")

    result = run_verify(tmp_path)
    assert result["baseline"]["drift"] is True
    assert result["summary"]["failed"] == 0  # the remaining assertion still passes
    assert len(result["baseline"]["diff"]["removed"]) == 1

    cli = runner.invoke(app, ["verify", "--root", str(tmp_path)])
    assert cli.exit_code == 1
    assert "assertion set drifted" in cli.output


def test_loosening_an_assertion_shows_as_one_modification(tmp_path: Path):
    _project(tmp_path)
    _freeze(tmp_path)
    # file_contains("keep me") -> file_exists on the same file: strictly weaker
    loosened = {"fail_to_pass": [{"checker": "file_exists", "file": "notes.txt"}],
                "pass_to_pass": ASSERTIONS["pass_to_pass"]}
    (tmp_path / "assertions.yaml").write_text(yaml.safe_dump(loosened, sort_keys=False), encoding="utf-8")

    difference = diff(load_assertions(tmp_path), load_baseline(tmp_path))
    assert difference["removed"] == []
    assert len(difference["modified"]) == 1
    change = difference["modified"][0]
    assert change["before"]["checker"] == "file_contains"
    assert change["after"]["checker"] == "file_exists"
    assert change["after"]["text"] == ""

    cli = runner.invoke(app, ["verify", "--root", str(tmp_path)])
    assert cli.exit_code == 1
    assert "file_contains" in cli.output and "->" in cli.output


def test_adding_an_assertion_is_reported_but_not_blocking(tmp_path: Path):
    _project(tmp_path)
    _freeze(tmp_path)
    extended = {
        "fail_to_pass": ASSERTIONS["fail_to_pass"],
        "pass_to_pass": ASSERTIONS["pass_to_pass"] + [{"checker": "regex_match", "file": "notes.txt",
                                                       "pattern": "keep"}],
    }
    (tmp_path / "assertions.yaml").write_text(yaml.safe_dump(extended, sort_keys=False), encoding="utf-8")

    result = run_verify(tmp_path)
    assert result["baseline"]["drift"] is False
    assert len(result["baseline"]["diff"]["added"]) == 1
    assert runner.invoke(app, ["verify", "--root", str(tmp_path)]).exit_code == 0


def test_freezing_again_clears_the_drift_and_records_the_reason(tmp_path: Path):
    _project(tmp_path)
    _freeze(tmp_path)
    trimmed = {"fail_to_pass": [], "pass_to_pass": ASSERTIONS["pass_to_pass"]}
    (tmp_path / "assertions.yaml").write_text(yaml.safe_dump(trimmed, sort_keys=False), encoding="utf-8")

    refused = runner.invoke(app, ["verify", "--root", str(tmp_path), "--freeze-baseline"])
    assert refused.exit_code == 2  # no --reason: refuse to widen silently

    accepted = runner.invoke(app, ["verify", "--root", str(tmp_path), "--freeze-baseline",
                                   "--reason", "the text moved into the spec"])
    assert accepted.exit_code == 0, accepted.output
    fresh = load_baseline(tmp_path)
    assert fresh["reason"] == "the text moved into the spec"
    assert fresh["assertions"]["fail_to_pass"] == []


def test_no_baseline_warns_and_report_calls_it_insufficient(tmp_path: Path):
    _project(tmp_path)
    assert not baseline_path(tmp_path).exists()

    result = run_verify(tmp_path)
    assert result["baseline"]["present"] is False
    assert result["summary"]["failed"] == 0

    cli = runner.invoke(app, ["verify", "--root", str(tmp_path)])
    assert cli.exit_code == 0
    assert "unprotected" in cli.output


def test_corrupt_baseline_is_a_configuration_error_not_a_missing_one(tmp_path: Path):
    _project(tmp_path)
    _freeze(tmp_path)
    baseline_path(tmp_path).write_text("{not json", encoding="utf-8")

    cli = runner.invoke(app, ["verify", "--root", str(tmp_path)])
    assert cli.exit_code == 2
    assert "baseline" in cli.output
