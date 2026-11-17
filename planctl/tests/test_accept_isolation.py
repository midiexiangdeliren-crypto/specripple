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
