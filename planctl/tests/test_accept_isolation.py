"""Regression for accept isolation: one basetemp per command.

The project pins `--basetemp=.pytest-tmp` in `addopts` because the Windows
sandbox cannot write the system temp directory, so the fixed path is deliberate.
What was not deliberate is that every accept shared it: pytest wipes basetemp on
entry, so a second command deleted the first one's `tmp_path` tree and every test
that touched `tmp_path` errored instead of failing. A fully green 305-test suite
reported 276 errors, and the run right after it reported none.

`_accept_env` now stamps a private path into `PYTEST_ADDOPTS` for each command.
An explicit `--basetemp` on the command line still wins, because pytest applies
`PYTEST_ADDOPTS` before argv -- that is what keeps the ten spec accepts that name
their own directory working unchanged.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import planctl  # noqa: E402


def test_accept_env_stamps_a_private_basetemp():
    first = planctl._accept_env("a")
    second = planctl._accept_env("b")
    assert first["PYTEST_ADDOPTS"].endswith("--basetemp=a")
    assert second["PYTEST_ADDOPTS"].endswith("--basetemp=b")
    # The old signature must keep working: callers that pass nothing get no
    # injected option, so the project's own addopts still decide the path.
    assert "--basetemp" not in planctl._accept_env()


def test_run_accept_gives_each_command_its_own_basetemp(tmp_path: Path, monkeypatch):
    seen: list[str] = []

    class _Done:
        returncode = 0
        stdout = ""
        stderr = ""

    def _fake_run(*args, **kwargs):
        seen.append(kwargs["env"]["PYTEST_ADDOPTS"])
        return _Done()

    monkeypatch.setattr(planctl.subprocess, "run", _fake_run)
    planctl.run_accept(tmp_path, "pytest -q", timeout=5)
    planctl.run_accept(tmp_path, "pytest -q", timeout=5)
    assert len(seen) == 2
    assert all("--basetemp=" in item for item in seen)
    assert seen[0] != seen[1], "two accepts shared one basetemp"


def test_accept_env_keeps_a_preexisting_pytest_addopts(monkeypatch):
    """An operator's own PYTEST_ADDOPTS must not be dropped by the isolation."""
    monkeypatch.setenv("PYTEST_ADDOPTS", "-p no:cacheprovider")
    env = planctl._accept_env("x")
    assert env["PYTEST_ADDOPTS"].startswith("-p no:cacheprovider")
    assert env["PYTEST_ADDOPTS"].endswith("--basetemp=x")


def _class_Done(returncode: int = 0):
    class _Done:
        pass
    _Done.returncode = returncode
    _Done.stdout = ""
    _Done.stderr = ""
    return _Done


def test_explicit_basetemp_parses_the_flag():
    assert planctl._explicit_basetemp("pytest -q --basetemp=.x tests/") == ".x"
    assert planctl._explicit_basetemp("pytest -q tests/") == ""
    # Only the flag form counts; a bare `--basetemp .x` is not produced by any
    # spec accept, and guessing at it would risk cleaning the wrong directory.
    assert planctl._explicit_basetemp("pytest --basetemp .x") == ""


def test_collect_evidence_precleans_leftover_basetemps_sequentially(tmp_path, monkeypatch):
    leftovers = [tmp_path / f".pytest-tmp-old{i}" for i in range(2)]
    for d in leftovers:
        d.mkdir()
        (d / "junk.txt").write_text("x", encoding="utf-8")
    item = planctl.SpecItem(id="SPEC-X", title="t", doc="d", line=1,
                            status="active", owner="human")
    item.accept = [
        {"id": "A1", "cmd": f"pytest -q --basetemp={d.name}", "expect": "rc0"}
        for d in leftovers
    ]
    entry = planctl.ItemEvidence(item=item)
    seen_at_command_time: list[list[bool]] = []

    def _fake_run_one(root, spec, accept_entry, timeout, runner="whitelist"):
        seen_at_command_time.append([d.exists() for d in leftovers])
        run = planctl.AcceptRun(item=spec.id, accept=accept_entry["id"],
                                cmd=accept_entry["cmd"], ran=True, rc=0,
                                touched=[spec.doc])
        return run

    monkeypatch.setattr(planctl, "_run_one", _fake_run_one)
    evidence = planctl.collect_evidence(tmp_path, [item])
    assert evidence[0].state == "verified"
    # Every leftover was gone before any command ran: the pre-clean is
    # sequential, so pytest's entry wipe has nothing left to delete and the
    # host delete guard never sees a dozen concurrent trash operations.
    assert seen_at_command_time == [[False, False], [False, False]]
    assert all(not d.exists() for d in leftovers)


def test_rmtree_quietly_treats_a_raising_guard_as_a_warning(tmp_path: Path, monkeypatch):
    target = tmp_path / "doomed"
    target.mkdir()

    def _raising_rmtree(*args, **kwargs):
        # The host delete guard replaces shutil.rmtree and raises out of it
        # even when ignore_errors=True is passed.
        raise OSError("[safe-delete] 操作失败")

    monkeypatch.setattr(planctl.shutil, "rmtree", _raising_rmtree)
    planctl._rmtree_quietly(target, retries=1)  # must not raise
