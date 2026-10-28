"""Windows code-page regressions: subprocess text is decoded as UTF-8, explicitly.

The bug these pin: `subprocess.run(..., text=True)` decodes with the *locale*
code page. On a Chinese Windows that is cp936, so git's UTF-8 output turns into
mojibake, and a hook whose stdout is cp936 hands the host bytes it cannot read
as UTF-8.

The first test below can only fail on a host whose locale is not UTF-8; the
second one fails on every platform if the explicit decode is dropped, because
it asserts the call itself. The hook test fails on every platform: a deny
reason carrying a Chinese path must still leave stdout pure ASCII, which is
exactly what `ensure_ascii=True` buys.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import planctl  # noqa: E402

PLANCTL = ROOT / "planctl.py"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def repo(tmp_path: Path) -> Path:
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.email", "test@example.com")
    git(tmp_path, "config", "user.name", "test")
    git(tmp_path, "config", "commit.gpgsign", "false")
    return tmp_path


def run_hook(root: Path, session: str = "s1") -> subprocess.CompletedProcess:
    """Invoke the real entry point with the bytes left untouched.

    `text=False` on purpose: the whole question is which bytes land on the
    pipe, and a text-mode reader would answer it for us.
    """
    payload = {"hook_event_name": "Stop", "cwd": str(root), "session_id": session}
    env = dict(os.environ, PLANCTL_BLOCK_DEDUPE="0")
    return subprocess.run(
        [sys.executable, str(PLANCTL), "hook"],
        input=json.dumps(payload).encode("utf-8"),
        capture_output=True, env=env, cwd=str(root),
    )


def test_git_output_decodes_chinese_text(tmp_path: Path) -> None:
    """A UTF-8 diff body survives `git_output` instead of becoming mojibake."""
    root = repo(tmp_path)
    write(root / "notes.md", "第一版\n")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "base")
    write(root / "notes.md", "退款窗口为 60 天。\n")

    code, out = planctl.git_output(root, "diff", "--", "notes.md")

    assert code == 0
    assert "退款窗口" in out


def test_git_output_pins_utf8_decoding_on_every_platform(tmp_path: Path, monkeypatch) -> None:
    """Locale-independent: the decode must be explicit in the call itself.

    The behavioural test above proves the fix where it matters, but passes for
    free on a UTF-8 host. This one is the portable fence: remove
    `encoding="utf-8"` and it fails everywhere.
    """
    seen: dict[str, object] = {}
    real_run = subprocess.run

    def spy(*args, **kwargs):
        seen.update(kwargs)
        return real_run(*args, **kwargs)

    monkeypatch.setattr(planctl.subprocess, "run", spy)
    planctl.git_output(tmp_path, "status")

    assert seen.get("encoding") == "utf-8"


def test_hook_decision_stays_ascii_when_the_reason_is_chinese(tmp_path: Path) -> None:
    """A deny reason with a Chinese path must still leave stdout as ASCII.

    Old behaviour: `ensure_ascii=False` plus a locale-encoded stdout, so the
    bytes were either not ASCII or not UTF-8 -- a host reading the pipe as
    UTF-8 could not decode them. Pure ASCII is valid UTF-8 by construction,
    which is what makes the decision readable under any host locale.
    """
    (tmp_path / "docs" / "plans").mkdir(parents=True)
    run_hook(tmp_path)  # first run: the governed tree exists, baseline is empty
    # A plan document without frontmatter is E1; its file name is Chinese, so
    # the deny reason -- which quotes the location -- cannot be ASCII itself.
    write(tmp_path / "docs" / "plans" / "中文计划.md", "# 没有 frontmatter 的计划\n")

    proc = run_hook(tmp_path)

    assert proc.returncode == 0
    proc.stdout.decode("ascii")  # raises if any non-ASCII byte survived
    decision = json.loads(proc.stdout.decode("utf-8"))
    assert decision["decision"] == "block"
    # the escapes decode back to the original text; escaping must not have
    # mangled it, only made it representable
    assert "中文计划.md" in decision["reason"]
