"""Generate the S6 smoke suite: white-box, deliberately shallow.

S6 exists to fill the empty cell of the 2x2. The agent's own suite (S1) and its
spec-augmented twin (S2) are non-independent but cover behaviour (kill rate
0.91). The structural checker (S5) is independent but blind to behaviour (0.00).
Nobody had a suite that is *both* non-independent and low-coverage, so H3 ("both
axes are necessary") could not be tested at all.

S6 is that suite: a session that can read the implementation writes only smoke
assertions -- imports resolve, symbols are callable, a typical call returns the
documented type, a plainly invalid input raises the documented exception. No
value, boundary, rounding, order or allocation is asserted.

The shallowness is imposed by the prompt, not discovered. That is a real
limitation and it is recorded as a deviation: coverage and "what kind of
assertion this is" stay collinear, exactly as they already are for S5. What
makes it worth measuring anyway is that this is what agents actually ship when
nobody asks for tests: a file that proves the package loads and is not empty.

Usage:
    python experiment7/make_s6.py            # write suites/S6/T{1..4}.py
    python experiment7/make_s6.py --only T1  # one task
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
RUNS = Path(
    os.environ.get(
        "EXP7_RUNS",
        Path.home() / ".qoderworkcn" / "workspace" / "mvrmpfiml37nrufw" / "exp7-runs",
    )
)
SUITES = HERE / "suites" / "S6"
PROMPT = HERE / "prompts" / "S6.txt"
RESULTS = HERE / "results"
SCRATCH = Path(os.environ.get("EXP7_SCRATCH", RUNS.parent))
LOGS = RESULTS / "s6-logs"

GOLDEN = {"T1": "T1-Bv-r1", "T2": "T2-Bv-r2", "T3": "T3-Bv-r2", "T4": "T4-Bv-r1"}
MODEL = "gpt-6.1-sol"
TURN_TIMEOUT = int(os.environ.get("EXP7_TURN_TIMEOUT", "900"))
SANDBOX = os.environ.get("EXP7_SANDBOX", "workspace-write")
IGNORE = ("__pycache__", ".pytest_cache", ".pytest-tmp", "logs", ".git")


def codex_prefix() -> list[str]:
    env = os.environ.get("CODEX_EXE")
    if env and Path(env).is_file():
        return [env]
    appdata = Path(os.environ.get("APPDATA", ""))
    native = (
        appdata
        / "npm/node_modules/@openai/codex/node_modules/@openai/codex-win32-x64"
        / "vendor/x86_64-pc-windows-msvc/bin/codex.exe"
    )
    if native.is_file():
        return [str(native)]
    found = shutil.which("codex.exe") or shutil.which("codex")
    if found and found.lower().endswith(".cmd"):
        return ["cmd.exe", "/c", found]
    return [found or "codex"]


def agent_env() -> dict[str, str]:
    env = dict(os.environ)
    python_dir = Path(sys.executable).parent
    extra = [str(python_dir), str(python_dir / "Scripts")]
    env["PATH"] = os.pathsep.join([*extra, env.get("PATH", "")])
    return env


def run_pytest(tree: Path, rel: str) -> tuple[int, str, str]:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", rel, "-p", "no:cacheprovider"],
        cwd=tree,
        env={
            **os.environ,
            "PYTHONPATH": str(tree / "src"),
            "PYTHONDONTWRITEBYTECODE": "1",
        },
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
    )
    full = (proc.stdout or "") + (proc.stderr or "")
    tail = [line for line in full.splitlines() if line.strip()]
    return proc.returncode, (tail[-1] if tail else ""), full


def _cleanup(path: Path) -> None:
    """Windows keeps directory handles a moment after the child exits, so the
    same tree that is undeletable now becomes deletable 100 ms later."""
    shutil.rmtree(path, ignore_errors=True)
    if path.exists():
        time.sleep(0.1)
        shutil.rmtree(path, ignore_errors=True)


def _read_bytes(path: Path, tries: int = 30) -> bytes:
    """Read a file an agent just wrote. On this host the handle outlives the
    process by a few hundred milliseconds, and the read raises WinError 5
    rather than blocking, so retry instead of failing a good run."""
    for _ in range(tries):
        try:
            return path.read_bytes()
        except PermissionError:
            time.sleep(0.1)
    raise PermissionError(f"still locked after {tries} tries: {path}")


def _extract_python(text: str) -> str | None:
    """Pick the test module out of the agent's final message.

    Files written by codex's shell subprocess carry an ACL this host refuses to
    read back (icacls is denied too), while `-o last.txt` is written by the codex
    process itself and reads fine. So the suite is taken from the printed source
    rather than from the tree. The tree copy still has to exist -- the agent was
    told to run it green -- but its bytes are not the transport.
    """
    blocks: list[str] = []
    cursor = 0
    while True:
        start = text.find("```python", cursor)
        if start == -1:
            break
        body_start = start + len("```python")
        end = text.find("```", body_start)
        if end == -1:
            break
        blocks.append(text[body_start:end].lstrip("\r\n"))
        cursor = end + 3
    with_tests = [block for block in blocks if "def test_" in block]
    return max(with_tests, key=len) if with_tests else None


def build_one(task: str) -> dict:
    source = RUNS / GOLDEN[task]
    if not source.is_dir():
        raise SystemExit(f"missing golden tree for {task}: {source}")
    LOGS.mkdir(parents=True, exist_ok=True)
    started = time.time()
    # The sandbox that codex runs under leaves files it writes with an ACL this
    # process cannot read back (icacls itself is denied). run7 wrote into the
    # agent workspace and read fine, so the scratch tree lives there too.
    SCRATCH.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=f"s6-{task}-", dir=SCRATCH))
    try:
        tree = tmp / "tree"
        shutil.copytree(source, tree, ignore=shutil.ignore_patterns(*IGNORE))
        prompt = PROMPT.read_text(encoding="utf-8")
        cmd = [
            *codex_prefix(),
            "exec",
            "-C",
            str(tree),
            "--skip-git-repo-check",
            "-s",
            SANDBOX,
            "--add-dir",
            str(Path(sys.executable).resolve().parent.parent),
            "--ephemeral",
            "-m",
            MODEL,
            "-c",
            "model_reasoning_effort=medium",
            "-o",
            str(LOGS / f"{task}-last.txt"),
            prompt,
        ]
        try:
            proc = subprocess.run(
                cmd,
                env=agent_env(),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=TURN_TIMEOUT,
            )
            rc, err = proc.returncode, proc.stderr
        except subprocess.TimeoutExpired:
            rc, err = 124, "timeout"
        (LOGS / f"{task}.err").write_text(err or "", encoding="utf-8")

        written = tree / "tests" / "test_smoke.py"
        message = (LOGS / f"{task}-last.txt").read_text(encoding="utf-8", errors="replace")
        text = _extract_python(message)
        if text is None:
            # Fall back to the tree in case the agent wrote the file but printed
            # no block, and the host happens to allow the read.
            try:
                text = _read_bytes(written).replace(b"\r\n", b"\n").decode("utf-8")
            except (PermissionError, FileNotFoundError):
                return {
                    "task": task,
                    "ok": False,
                    "reason": f"no suite produced (codex rc={rc}); said: {message[:200]}",
                }
        SUITES.mkdir(parents=True, exist_ok=True)
        (SUITES / f"{task}.py").write_text(text, encoding="utf-8")
        return {
            "task": task,
            "ok": True,
            "tests": text.count("\ndef test_") + int(text.lstrip().startswith("def test_")),
            "lines": len(text.splitlines()),
            "seconds": round(time.time() - started, 1),
            "agent_says": [line for line in message.splitlines() if "passed" in line][:1],
        }
    finally:
        if os.environ.get("S6_KEEP"):
            print("kept:", tmp)
        else:
            _cleanup(tmp)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="+", default=None)
    args = ap.parse_args()
    tasks = args.only or sorted(GOLDEN)
    for task in tasks:
        result = build_one(task)
        print(result)
        if not result["ok"]:
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
