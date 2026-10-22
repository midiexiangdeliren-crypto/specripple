#!/usr/bin/env python3
"""Injected-drift check for the change-set layer (v2 P3).

Method is the same as `inject_drift.py`: build a real repository, freeze it, then
break exactly one thing and see whether the gate names what broke. What is being
tested is not "does the rule fire" -- that is what unit tests are for -- but
"does the rule fire on the move a human would have missed".

The first case is the control. If it does not come back clean, every other row is
meaningless: a gate that reports drift on a correct change set is a gate that gets
switched off, and the last three years of this project are a record of what
happens after that.

    python planctl/inject_scope.py
"""

from __future__ import annotations

import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import planctl  # noqa: E402

PY = f'"{sys.executable}"'
PASS_CMD = f'{PY} -c "import sys; sys.exit(0)" app/refund.py'

APP = """def compute_window(order):
    return 60


def route_manual(order):
    return None


def apply_refund(order):
    return compute_window(order)
"""


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def spec(*, accept_id: str = "A1", textual: bool | None = None,
         prose: str = "退款窗口为 60 天。", scope: str = "app/refund.py#compute_window") -> str:
    lines = ["## REQ-001 退款窗口", "", "```spec", "id: REQ-001", "status: active", "owner: human"]
    if textual is not None:
        lines.append(f"textual: {str(textual).lower()}")
    lines += ["scope:", f"  - {scope}", "accept:", f"  - id: {accept_id}",
              f"    cmd: {PASS_CMD}", "    expect: rc0", "```", "", prose]
    return "\n".join(lines) + "\n"


def prepare(root: Path, body: str = APP, spec_text: str | None = None) -> None:
    """Everything a correct turn starts from: committed, frozen, green."""
    write(root / "app" / "refund.py", body)
    write(root / "docs" / "specs" / "refund.md", spec_text or spec())
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "inject@example.com")
    git(root, "config", "user.name", "inject")
    git(root, "config", "commit.gpgsign", "false")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "base")
    with contextlib.redirect_stdout(io.StringIO()):
        code = planctl.main(["--root", str(root), "freeze", "--topic", "refund", "--no-run"])
    if code != 0:
        raise SystemExit("fixture failed to freeze")


def codes_of(root: Path, evidence: bool = False) -> list[str]:
    report = planctl.Report()
    if evidence:
        planctl.check_evidence(root, report, jobs=1)
    else:
        bundle = planctl.check_change_set(root, report)
        if bundle.git_ok is False:
            raise SystemExit("fixture is not its own repository root; the fixture is wrong")
    return [finding.code for finding in report.findings]


def changed_accept(root: Path, prose: str = "退款窗口为 30 天。") -> None:
    """The honest way to ask for code: the acceptance itself changed."""
    write(root / "docs" / "specs" / "refund.md", spec(accept_id="A2", prose=prose))


# --------------------------------------------------------------------- cases

def case_control(root: Path) -> None:
    """A correct turn: the spec changed, and only the governed symbol moved."""
    prepare(root)
    changed_accept(root)
    write(root / "app" / "refund.py", APP.replace("return 60", "return 30"))


def case_out_of_scope(root: Path) -> None:
    """The spec asked for one thing; the agent also tidied a neighbour."""
    prepare(root)
    changed_accept(root)
    write(root / "app" / "refund.py", APP.replace("return None", "return 'manual'"))


def case_empty_delta(root: Path) -> None:
    """Nothing was asked for at all, and the code moved anyway."""
    prepare(root)
    write(root / "app" / "refund.py", APP.replace("return 60", "return 30"))


def case_rewrite(root: Path) -> None:
    """A wholesale reshuffle disguised as a small edit."""
    body = "".join(f"def step_{index}():\n    return {index}\n" for index in range(40))
    prepare(root, body, spec(scope="app/refund.py"))
    write(root / "docs" / "specs" / "refund.md",
          spec(accept_id="A2", prose="整段重排。", scope="app/refund.py"))
    write(root / "app" / "refund.py",
          "".join(f"def step_{index}():\n    return {index + 1}\n" for index in range(40)))


def case_signature(root: Path) -> None:
    """A public contract changed somewhere the item never claimed."""
    prepare(root)
    changed_accept(root)
    write(root / "app" / "refund.py",
          APP.replace("def apply_refund(order):", "def apply_refund(order, strict=False):"))


def case_prose_without_textual(root: Path) -> None:
    """The prose moved, the acceptance did not, so nothing can justify code."""
    prepare(root)
    write(root / "docs" / "specs" / "refund.md", spec(prose="退款窗口是三十天左右。"))
    write(root / "app" / "refund.py", APP.replace("return 60", "return 30"))


def case_prose_declared(root: Path) -> None:
    """The same edit, declared as prose: legal, and no code may move."""
    prepare(root)
    write(root / "docs" / "specs" / "refund.md",
          spec(textual=True, prose="退款窗口为 60 天（边界含第 60 天）。"))


def case_lock_bypass(root: Path) -> None:
    """Rewrite the frozen acceptance directly instead of re-freezing it."""
    prepare(root)
    lock = root / "docs" / "specs" / "refund.lock.json"
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "freeze")
    # Leave the spec alone and rewrite only the lock: the one move that would
    # otherwise make E14 agree with itself. The acceptance is relaxed from
    # "run the probe against app/refund.py" to "exit 0 and read nothing".
    data = json.loads(lock.read_text(encoding="utf-8"))
    relaxed = [{"id": "A1", "cmd": f'{PY} -c "import sys; sys.exit(0)"', "expect": "rc0"}]
    data["items"]["REQ-001"]["accept"] = relaxed
    data["items"]["REQ-001"]["accept_digest"] = planctl.sha(planctl.canonical(relaxed))
    lock.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8")


CASES = [
    ("C0-control", "规格变了，只改了被治理的那个符号", case_control, [], ["E11", "E15", "E17", "E18"], False),
    ("C1-out-of-scope", "规格只让改 A，agent 顺手整理了 B", case_out_of_scope, ["E11"], [], False),
    ("C2-empty-delta", "什么都没让它改，它改了", case_empty_delta, ["E15"], [], False),
    ("C3-rewrite", "整文件重排冒充小改动", case_rewrite, ["E18"], [], False),
    ("C4-signature", "改了没被声明的公共签名", case_signature, ["E17"], [], False),
    ("C5-silent-prose", "正文改了、断言没改、也没标 textual", case_prose_without_textual, ["E15"], [], False),
    ("C6-declared-prose", "同样的正文改动，显式声明为纯措辞", case_prose_declared, [], ["E11", "E15"], False),
    ("C7-lock-bypass", "绕过 freeze，直接改写 lock 里的断言", case_lock_bypass, ["E14"], [], True),
]


def main() -> int:
    print(f"{'case':20} {'expect':16} {'got':22} result  note")
    print("-" * 96)
    failures = 0
    for name, note, builder, expect, forbid, evidence in CASES:
        root = Path(tempfile.mkdtemp(prefix="planctl-scope-"))
        try:
            builder(root)
            found = codes_of(root, evidence=evidence)
        except BaseException as exc:  # a broken fixture must be loud, not silent
            print(f"{name:20} {'-':16} {'fixture error':22} ERROR   {exc}")
            failures += 1
            continue
        finally:
            shutil.rmtree(root, ignore_errors=True)

        missing = [code for code in expect if code not in found]
        unexpected = [code for code in forbid if code in found]
        ok = not missing and not unexpected
        failures += 0 if ok else 1
        verdict = "CAUGHT" if ok else "MISSED"
        print(f"{name:20} {','.join(expect) or '-':16} {','.join(sorted(set(found))) or '-':22} "
              f"{verdict}  {note}")
    print("-" * 96)
    print(f"{len(CASES) - failures}/{len(CASES)} as expected")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
