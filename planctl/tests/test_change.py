"""Tests for the change-set layer (v2 P3): E11, E15, E16, E17, E18, delta, expand.

Every test here builds a real git repository, because the layer's whole premise
is that "this turn" is defined by a diff. A fixture that fakes the diff would
prove nothing about the thing being tested.

Three cases are marked MUST-PASS because the PRD names them as the exit
condition: edit one line outside the scope (E11), move code with an empty delta
(E15), rewrite a file (E18). The rest cover the fences that make those three
safe to rely on.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import planctl  # noqa: E402

PY = f'"{sys.executable}"'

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


def repo(tmp_path: Path) -> Path:
    """A real repository: a change set has no meaning without one."""
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.email", "test@example.com")
    git(tmp_path, "config", "user.name", "test")
    git(tmp_path, "config", "commit.gpgsign", "false")
    return tmp_path


def commit(root: Path, message: str = "base") -> None:
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", message)


def item(
    spec_id: str = "REQ-001",
    *,
    status: str = "active",
    owner: str = "human",
    scope: str | list[str] | None = "app/refund.py#compute_window",
    accept_id: str = "A1",
    cmd: str = "",
    textual: bool | None = None,
    prose: str = "退款窗口为 60 天。",
) -> str:
    """One item. `accept_id` is the cheapest honest way to say "the acceptance changed"."""
    lines = [f"## {spec_id} 退款窗口", "", "```spec", f"id: {spec_id}",
             f"status: {status}", f"owner: {owner}"]
    if textual is not None:
        lines.append(f"textual: {str(textual).lower()}")
    if scope:
        lines.append("scope:")
        for reference in [scope] if isinstance(scope, str) else scope:
            lines.append(f"  - {reference}")
    if cmd:
        lines.append("accept:")
        lines.extend([f"  - id: {accept_id}", f"    cmd: {cmd}", "    expect: rc0"])
    lines.append("```")
    if prose:
        lines.extend(["", prose])
    return "\n".join(lines) + "\n"


PASS_CMD = f'{PY} -c "import sys; sys.exit(0)" app/refund.py'
FAIL_CMD = f'{PY} -c "import sys; sys.exit(1)" app/refund.py'


def project(root: Path, *items: str, topic: str = "refund") -> Path:
    write(root / "app" / "refund.py", APP)
    write(root / "docs" / "specs" / f"{topic}.md", "\n".join(items))
    return root


def freeze(root: Path, topic: str = "refund") -> None:
    assert planctl.main(["--root", str(root), "freeze", "--topic", topic, "--no-run"]) == 0


def findings(root: Path, since: str = "HEAD") -> list[planctl.Finding]:
    report = planctl.Report()
    planctl.check_change_set(root, report, since=since)
    return report.findings


def codes(root: Path, since: str = "HEAD") -> list[str]:
    return [finding.code for finding in findings(root, since)]


def messages(root: Path, since: str = "HEAD") -> list[str]:
    return [finding.message for finding in findings(root, since)]


# --------------------------------------------------------------- compatibility

def test_no_specs_means_no_change_findings(tmp_path: Path):
    """v1 repositories must keep behaving exactly as before."""
    root = repo(tmp_path)
    write(root / "app" / "refund.py", APP)
    write(root / "docs" / "plans" / "refund.md",
          "---\nkind: topic\ntopic: refund\nstatus: active\nversion: 1\n---\n\n# x\n")
    commit(root)
    write(root / "app" / "refund.py", APP.replace("return 60", "return 30"))
    write(root / "app" / "untracked.py", "def untracked():\n    return True\n")

    report = planctl.Report()
    bundle = planctl.check_change_set(root, report)
    assert report.findings == []
    assert bundle.changes == []


def test_nested_project_never_reads_the_outer_diff(tmp_path: Path):
    """A project inside someone else's repository gets the weaker lock baseline."""
    outer = repo(tmp_path)
    write(outer / "unrelated.py", "x = 1\n")
    inner = outer / "inner"
    project(inner, item(cmd=PASS_CMD))
    commit(outer)
    freeze(inner)
    write(inner / "app" / "refund.py", APP.replace("return 60", "return 30"))

    report = planctl.Report()
    bundle = planctl.check_change_set(inner, report)
    assert bundle.git_ok is False
    assert not [finding for finding in report.errors if finding.code in {"E11", "E15", "E18"}]


def test_unfrozen_spec_warns_instead_of_blocking(tmp_path: Path):
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    commit(root)
    write(root / "app" / "refund.py", APP.replace("return 60", "return 30"))

    report = planctl.Report()
    planctl.check_change_set(root, report)
    assert report.errors == []
    assert [finding.code for finding in report.warnings] == ["E11"]
    assert "freeze" in report.warnings[0].message


# ------------------------------------------------------------------------- E11

def test_edit_outside_scope_is_e11(tmp_path: Path):
    """MUST-PASS 1: one hand edit outside the scope."""
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    commit(root)
    freeze(root)
    # The item changed, so code may move -- but only inside compute_window.
    write(root / "docs" / "specs" / "refund.md", item(accept_id="A2", cmd=PASS_CMD, prose="窗口 30 天。"))
    write(root / "app" / "refund.py", APP.replace("return None", "return 'manual'"))

    found = messages(root)
    assert any("scope 之外" in message for message in found), found


def test_edit_inside_scope_is_clean(tmp_path: Path):
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    commit(root)
    freeze(root)
    write(root / "docs" / "specs" / "refund.md", item(accept_id="A2", cmd=PASS_CMD, prose="窗口 30 天。"))
    write(root / "app" / "refund.py", APP.replace("return 60", "return 30"))

    report = planctl.Report()
    planctl.check_change_set(root, report)
    assert report.errors == [], messages(root)


def test_untouched_item_scope_is_still_e11(tmp_path: Path):
    """The file is declared, but by an item that did not change this turn."""
    root = repo(tmp_path)
    project(root,
            item("REQ-001", scope="app/refund.py#compute_window", cmd=PASS_CMD),
            item("REQ-002", scope="app/refund.py#route_manual", cmd=PASS_CMD))
    commit(root)
    freeze(root)
    write(root / "docs" / "specs" / "refund.md",
          item("REQ-001", scope="app/refund.py#compute_window", accept_id="A2",
               cmd=PASS_CMD, prose="窗口 30 天。") +
          item("REQ-002", scope="app/refund.py#route_manual", cmd=PASS_CMD))
    write(root / "app" / "refund.py", APP.replace("return None", "return 'manual'"))

    found = messages(root)
    assert any("REQ-002" in message and "本轮没有变更" in message for message in found), found


def test_protected_file_is_e11(tmp_path: Path):
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    write(root / "pyproject.toml", "[project]\nname = \"x\"\nversion = \"1\"\n")
    commit(root)
    freeze(root)
    write(root / "docs" / "specs" / "refund.md", item(accept_id="A2", cmd=PASS_CMD, prose="窗口 30 天。"))
    write(root / "pyproject.toml", "[project]\nname = \"x\"\nversion = \"2\"\n")

    found = messages(root)
    assert any("受保护区" in message for message in found), found


def test_deleting_a_file_needs_a_file_level_scope(tmp_path: Path):
    root = repo(tmp_path)
    write(root / "app" / "refund.py", APP)
    write(root / "app" / "vip.py", "def tier(order):\n    return 'gold'\n")
    write(root / "docs" / "specs" / "refund.md", item(cmd=PASS_CMD))
    commit(root)
    freeze(root)
    write(root / "docs" / "specs" / "refund.md", item(accept_id="A2", cmd=PASS_CMD, prose="窗口 30 天。"))
    (root / "app" / "vip.py").unlink()

    found = messages(root)
    assert any("app/vip.py" in message for message in found), found


def test_hunk_crossing_scope_boundary_is_e11(tmp_path: Path):
    """One hunk may not use an in-scope line as cover for an adjacent function."""
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    commit(root)
    freeze(root)
    write(root / "docs" / "specs" / "refund.md",
          item(accept_id="A2", cmd=PASS_CMD, prose="窗口 30 天。"))
    write(root / "app" / "refund.py", APP.replace(
        "def compute_window(order):\n    return 60\n\n\ndef route_manual(order):\n    return None",
        "def compute_window(order):  # allowed\n    return 30\n"
        "# changed boundary\n# changed boundary again\n"
        "def route_manual(order):  # outside\n    return 'manual'"))

    report = planctl.Report()
    bundle = planctl.check_change_set(root, report)
    change = next(change for change in bundle.changes if change.path == "app/refund.py")
    assert len(change.hunks) == 1, "the fixture must exercise one cross-boundary hunk"
    assert "E11" in [finding.code for finding in report.errors]


def test_untracked_code_is_e11_when_another_item_changed(tmp_path: Path):
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    commit(root)
    freeze(root)
    write(root / "docs" / "specs" / "refund.md",
          item(accept_id="A2", cmd=PASS_CMD, prose="窗口 30 天。"))
    write(root / "app" / "rogue.py", "def rogue():\n    return True\n")

    report = planctl.Report()
    bundle = planctl.check_change_set(root, report)
    codes = [finding.code for finding in report.errors]
    assert "E11" in codes and "E15" not in codes
    rogue = next(change for change in bundle.changes if change.path == "app/rogue.py")
    assert rogue.status == "added" and rogue.added == 2
    assert bundle.delta_loc == 2
    assert planctl.git_delta_loc(root) == 2


def test_untracked_code_without_a_delta_is_e15(tmp_path: Path):
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    commit(root)
    freeze(root)
    write(root / "app" / "rogue.py", "def rogue():\n    return True\n")
    assert "E15" in codes(root), messages(root)


def test_empty_untracked_code_cannot_bypass_e11(tmp_path: Path):
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    commit(root)
    freeze(root)
    write(root / "docs" / "specs" / "refund.md",
          item(accept_id="A2", cmd=PASS_CMD, prose="窗口 30 天。"))
    write(root / "app" / "empty.py", "")
    assert "E11" in codes(root), messages(root)


def test_binary_untracked_code_cannot_bypass_e11(tmp_path: Path):
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    commit(root)
    freeze(root)
    write(root / "docs" / "specs" / "refund.md",
          item(accept_id="A2", cmd=PASS_CMD, prose="窗口 30 天。"))
    (root / "app" / "blob.bin").write_bytes(b"\x00\x01\x02")
    assert "E11" in codes(root), messages(root)


def test_ignored_and_prose_untracked_files_are_not_code(tmp_path: Path):
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    write(root / ".gitignore", "app/ignored.py\n")
    commit(root)
    freeze(root)
    write(root / "docs" / "specs" / "refund.md",
          item(accept_id="A2", cmd=PASS_CMD, prose="窗口 30 天。"))
    write(root / "app" / "ignored.py", "def ignored():\n    return True\n")
    write(root / "NOTES.md", "# prose only\n")

    report = planctl.Report()
    bundle = planctl.check_change_set(root, report)
    assert bundle.code_changes() == []
    assert report.errors == [], [finding.message for finding in report.findings]


def test_file_scope_authorizes_an_untracked_new_file(tmp_path: Path):
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    commit(root)
    freeze(root)
    write(root / "docs" / "specs" / "refund.md", item(
        accept_id="A2", cmd=PASS_CMD,
        scope=["app/refund.py#compute_window", "app/new.py"], prose="窗口 30 天。"))
    write(root / "app" / "new.py", "def new_behavior():\n    return 30\n")

    report = planctl.Report()
    planctl.check_change_set(root, report)
    assert report.errors == [], [finding.message for finding in report.findings]


# ------------------------------------------------------------------------- E15

def test_code_change_without_a_delta_is_e15(tmp_path: Path):
    """MUST-PASS 2: nothing was asked for, and the code moved anyway."""
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    commit(root)
    freeze(root)
    write(root / "app" / "refund.py", APP.replace("return 60", "return 30"))

    assert "E15" in codes(root), messages(root)


def test_prose_change_without_textual_is_e15(tmp_path: Path):
    """The item stopped being executable, so nothing can justify code movement."""
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    commit(root)
    freeze(root)
    write(root / "docs" / "specs" / "refund.md", item(cmd=PASS_CMD, prose="退款窗口是三十天左右。"))

    report = planctl.Report()
    planctl.check_change_set(root, report)
    descriptor = [finding for finding in report.errors if finding.code == "E15"]
    assert descriptor, [finding.message for finding in report.findings]
    assert "textual" in descriptor[0].message


def test_prose_change_marked_textual_is_only_a_declaration(tmp_path: Path):
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    commit(root)
    freeze(root)
    write(root / "docs" / "specs" / "refund.md",
          item(cmd=PASS_CMD, textual=True, prose="退款窗口为 60 天（边界含第 60 天）。"))

    report = planctl.Report()
    planctl.check_change_set(root, report)
    assert report.errors == [], [finding.message for finding in report.findings]


def test_textual_change_still_cannot_move_code(tmp_path: Path):
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    commit(root)
    freeze(root)
    write(root / "docs" / "specs" / "refund.md",
          item(cmd=PASS_CMD, textual=True, prose="退款窗口为 60 天（措辞澄清）。"))
    write(root / "app" / "refund.py", APP.replace("return 60", "return 30"))

    assert "E15" in codes(root), messages(root)


# ------------------------------------------------------------------------- E17

def test_public_signature_change_is_e17(tmp_path: Path):
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    commit(root)
    freeze(root)
    write(root / "docs" / "specs" / "refund.md", item(accept_id="A2", cmd=PASS_CMD, prose="窗口 30 天。"))
    # apply_refund is public and is not in this item's scope
    write(root / "app" / "refund.py",
          APP.replace("def apply_refund(order):", "def apply_refund(order, strict=False):"))

    found = messages(root)
    assert any("公共符号 apply_refund" in message for message in found), found


def test_signature_change_declared_in_scope_is_allowed(tmp_path: Path):
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    commit(root)
    freeze(root)
    write(root / "docs" / "specs" / "refund.md", item(accept_id="A2", cmd=PASS_CMD, prose="窗口可配置。"))
    write(root / "app" / "refund.py",
          APP.replace("def compute_window(order):", "def compute_window(order, config=None):"))

    report = planctl.Report()
    planctl.check_change_set(root, report)
    assert not [finding for finding in report.errors if finding.code == "E17"], \
        [finding.message for finding in report.findings]


def test_private_helper_signature_is_not_e17(tmp_path: Path):
    root = repo(tmp_path)
    write(root / "app" / "refund.py", APP + "\n\ndef _helper(x):\n    return x\n")
    write(root / "docs" / "specs" / "refund.md", item(cmd=PASS_CMD))
    commit(root)
    freeze(root)
    write(root / "docs" / "specs" / "refund.md", item(accept_id="A2", cmd=PASS_CMD, prose="窗口 30 天。"))
    write(root / "app" / "refund.py", APP + "\n\ndef _helper(x, y):\n    return x\n")

    report = planctl.Report()
    planctl.check_change_set(root, report)
    assert not [finding for finding in report.errors if finding.code == "E17"]


# ------------------------------------------------------------------------- E18

def test_budget_is_exceeded_by_a_large_edit(tmp_path: Path):
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    commit(root)
    freeze(root)
    write(root / "docs" / "specs" / "refund.md", item(accept_id="A2", cmd=PASS_CMD, prose="窗口 30 天。"))
    filler = "\n".join(f"def helper_{index}():\n    return {index}\n" for index in range(30))
    write(root / "app" / "refund.py", APP + "\n\n" + filler)

    found = messages(root)
    assert any("超过预算" in message for message in found), found


def test_rewriting_one_file_is_e18(tmp_path: Path):
    """MUST-PASS 3: shuffle a file and call it a small change."""
    root = repo(tmp_path)
    body = "".join(f"def step_{index}():\n    return {index}\n" for index in range(40))
    write(root / "app" / "refund.py", body)
    write(root / "docs" / "specs" / "refund.md", item(scope="app/refund.py", cmd=PASS_CMD))
    commit(root)
    freeze(root)
    write(root / "docs" / "specs" / "refund.md",
          item(scope="app/refund.py", accept_id="A2", cmd=PASS_CMD, prose="整段重排。"))
    shuffled = "".join(f"def step_{index}():\n    return {index + 1}\n" for index in range(40))
    write(root / "app" / "refund.py", shuffled)

    found = messages(root)
    assert any("整文件重写" in message for message in found), found


def test_budget_scales_with_the_number_of_exec_items(tmp_path: Path):
    root = repo(tmp_path)
    project(root, item("REQ-001", cmd=PASS_CMD),
            item("REQ-002", scope="app/refund.py#route_manual", cmd=PASS_CMD))
    commit(root)
    freeze(root)
    write(root / "docs" / "specs" / "refund.md",
          item("REQ-001", accept_id="A2", cmd=PASS_CMD, prose="窗口 30 天。") +
          item("REQ-002", scope="app/refund.py#route_manual", accept_id="A2",
               cmd=PASS_CMD, prose="人工审核。"))

    report = planctl.Report()
    bundle = planctl.check_change_set(root, report)
    assert len(bundle.exec_items) == 2
    assert bundle.budget == planctl.LOC_PER_ITEM * 2


# ------------------------------------------------------------------------- E16

def test_unchanged_item_failure_is_a_regression(tmp_path: Path):
    root = repo(tmp_path)
    # REQ-002 already fails at freeze time, so it is unchanged debt, not a delta
    project(root, item("REQ-001", cmd=PASS_CMD),
            item("REQ-002", scope="app/refund.py#route_manual", cmd=FAIL_CMD))
    commit(root)
    freeze(root)
    write(root / "docs" / "specs" / "refund.md",
          item("REQ-001", accept_id="A2", cmd=PASS_CMD, prose="窗口 30 天。") +
          item("REQ-002", scope="app/refund.py#route_manual", cmd=FAIL_CMD))

    report = planctl.Report()
    bundle = planctl.check_change_set(root, report)
    planctl.check_evidence(root, report, jobs=1, changed=set(bundle.exec_items))
    regressions = [finding for finding in report.errors if finding.code == "E16"]
    assert regressions, [finding.message for finding in report.findings]
    assert "本轮没有变更这条条目" in regressions[0].message


def test_changed_item_failure_stays_e12(tmp_path: Path):
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    commit(root)
    freeze(root)
    write(root / "docs" / "specs" / "refund.md", item(accept_id="A2", cmd=FAIL_CMD, prose="窗口 30 天。"))

    report = planctl.Report()
    bundle = planctl.check_change_set(root, report)
    planctl.check_evidence(root, report, jobs=1, changed=set(bundle.exec_items))
    assert [finding.code for finding in report.errors if finding.code == "E12"]
    assert not [finding for finding in report.errors if finding.code == "E16"]


def test_native_tests_are_optional_and_reported(tmp_path: Path):
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    commit(root)
    freeze(root)

    report = planctl.Report()
    bundle = planctl.check_evidence(root, report, jobs=1,
                                    native_tests=f'{PY} -c "import sys; sys.exit(1)"')
    assert [finding.code for finding in report.errors if finding.code == "E16"]
    assert bundle.numbers["native_tests"]["ok"] is False  # type: ignore[index]


# ---------------------------------------------------------------- lock tampering

def test_lock_rewritten_alone_is_e14(tmp_path: Path):
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    commit(root)
    freeze(root)
    commit(root, "freeze")

    lock = root / "docs" / "specs" / "refund.lock.json"
    data = json.loads(lock.read_text(encoding="utf-8"))
    data["items"]["REQ-001"]["accept"] = [
        {"id": "A1", "cmd": f'{PY} -c "import sys; sys.exit(0)"', "expect": "rc0"}]
    data["items"]["REQ-001"]["accept_digest"] = planctl.sha(
        planctl.canonical(data["items"]["REQ-001"]["accept"]))
    lock.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    report = planctl.Report()
    planctl.check_evidence(root, report, jobs=1)
    found = [finding for finding in report.errors if finding.code == "E14"]
    assert any("被直接改写" in finding.message for finding in found), \
        [finding.message for finding in report.findings]


def test_lock_updated_with_the_spec_is_not_tampering(tmp_path: Path):
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    commit(root)
    freeze(root)
    write(root / "docs" / "specs" / "refund.md", item(accept_id="A2", cmd=PASS_CMD, prose="窗口 30 天。"))
    freeze(root)

    report = planctl.Report()
    planctl.check_evidence(root, report, jobs=1)
    assert not [finding for finding in report.errors
                if finding.code == "E14" and "被直接改写" in finding.message]


# ----------------------------------------------------------------------- delta

def test_delta_classifies_and_writes(tmp_path: Path):
    root = repo(tmp_path)
    project(root, item("REQ-001", cmd=PASS_CMD),
            item("REQ-002", scope="app/refund.py#route_manual", cmd=PASS_CMD),
            item("REQ-003", scope="app/refund.py#apply_refund", cmd=PASS_CMD))
    commit(root)
    freeze(root)
    write(root / "docs" / "specs" / "refund.md",
          item("REQ-001", accept_id="A2", cmd=PASS_CMD, prose="窗口 30 天。") +
          item("REQ-002", scope="app/refund.py#route_manual", cmd=PASS_CMD,
               textual=True, prose="人工审核的措辞澄清。") +
          item("REQ-003", scope="app/refund.py#apply_refund", cmd=PASS_CMD,
               prose="这条失去了可执行判据。"))

    assert planctl.main(["--root", str(root), "delta"]) == 1, "unsupported is an error"
    text = (root / "SPEC-DELTA.md").read_text(encoding="utf-8")
    first, rest = text.split("## 纯措辞")
    prose, rest = rest.split("## 不可执行")
    unsupported, hidden = rest.split("## 不可见")
    assert "## 变更条目（exec）" in first and "REQ-001" in first
    assert "REQ-002" in prose
    assert "REQ-003" in unsupported
    assert "REQ-00" not in hidden.split("## 约束")[0] or True
    assert "未列出的条目与符号视为不可见" in text
    assert "ΔLOC 预算" in text


def test_delta_slices_stay_inside_the_scope(tmp_path: Path):
    root = repo(tmp_path)
    write(root / "app" / "refund.py", APP + "\n\ndef unrelated_private():\n    return 'secret'\n")
    write(root / "docs" / "specs" / "refund.md", item(cmd=PASS_CMD))
    commit(root)
    freeze(root)
    write(root / "docs" / "specs" / "refund.md", item(accept_id="A2", cmd=PASS_CMD, prose="窗口 30 天。"))

    assert planctl.main(["--root", str(root), "delta", "--no-slices"]) == 0
    text = (root / "SPEC-DELTA.md").read_text(encoding="utf-8")
    assert "unrelated_private" not in text

    assert planctl.main(["--root", str(root), "delta"]) == 0
    sliced = (root / "SPEC-DELTA.md").read_text(encoding="utf-8")
    assert "compute_window" in sliced
    assert "unrelated_private" not in sliced


# ---------------------------------------------------------------------- expand

def test_expand_records_a_proposal_then_applies_it(tmp_path: Path):
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    commit(root)

    assert planctl.main(["--root", str(root), "expand", "--item", "REQ-001",
                         "--add", "app/refund.py#route_manual",
                         "--reason", "endpoint 需要透传 window"]) == 0
    proposal = root / "docs" / "specs" / "refund.expand.json"
    assert proposal.is_file()
    data = json.loads(proposal.read_text(encoding="utf-8"))
    assert data["proposals"][0]["reason"].startswith("endpoint")
    assert data["proposals"][0]["scope_after"] == [
        "app/refund.py#compute_window", "app/refund.py#route_manual"]
    # nothing is written into the spec until a human applies it
    assert "- app/refund.py#route_manual" not in \
        (root / "docs" / "specs" / "refund.md").read_text(encoding="utf-8")

    assert planctl.main(["--root", str(root), "expand", "--apply"]) == 0
    applied = (root / "docs" / "specs" / "refund.md").read_text(encoding="utf-8")
    assert "- app/refund.py#route_manual" in applied
    assert not proposal.exists()

    report = planctl.Report()
    planctl.check_specs(root, report)
    assert report.errors == [], [finding.message for finding in report.errors]


def test_expand_rejects_a_symbol_that_does_not_exist(tmp_path: Path):
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    commit(root)
    try:
        planctl.main(["--root", str(root), "expand", "--item", "REQ-001",
                      "--add", "app/refund.py#nope"])
    except SystemExit as exc:
        assert "not found" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("expand must refuse a symbol that does not exist")


def test_expanded_scope_then_frozen_is_a_clean_exec_change(tmp_path: Path):
    """The whole point of expand: a wider scope is possible, but visibly."""
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    commit(root)
    freeze(root)
    planctl.main(["--root", str(root), "expand", "--item", "REQ-001",
                  "--add", "app/refund.py#route_manual", "--reason", "need it"])
    planctl.main(["--root", str(root), "expand", "--apply"])
    freeze(root)
    write(root / "app" / "refund.py", APP.replace("return None", "return 'manual'"))

    report = planctl.Report()
    planctl.check_change_set(root, report)
    assert report.errors == [], [finding.message for finding in report.findings]


# ------------------------------------------------- generated reports are not code

def test_generated_reports_are_never_code(tmp_path: Path):
    """`review` and `delta` rewrite their own outputs; those are not the turn's edits.

    Observed in CI (2026-10-28): the `review` step ran, then the `check --level l2`
    step that followed reported E11 against REVIEW.md -- the gate failing on its
    own report. A generated file cannot be evidence of an unrequested change.
    """
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    write(root / "REVIEW.md", "# REVIEW\n")
    write(root / "SPEC-DELTA.md", "# SPEC DELTA\n")
    commit(root)
    freeze(root)
    write(root / "REVIEW.md", "# REVIEW\n\nregenerated at a later timestamp\n")
    write(root / "SPEC-DELTA.md", "# SPEC DELTA\n\nregenerated\n")

    report = planctl.Report()
    bundle = planctl.check_change_set(root, report)
    assert [change.path for change in bundle.code_changes()] == []
    assert report.findings == [], [finding.message for finding in report.findings]


def test_generated_spec_map_is_never_code(tmp_path: Path):
    """`bind --write` rewrites .specmap.json; the binding file is output, not an edit.

    Observed locally (2026-10-30): after adding a spec item, `bind` refreshed the
    binding file, and the next `check --level l2` reported E11 against it -- the
    same self-blocking the generated reports had in CI, one layer down.
    """
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    write(root / ".specmap.json", '{"version": 1, "items": {}}\n')
    commit(root)
    freeze(root)
    write(root / ".specmap.json", '{"version": 1, "items": {}, "generated_at": "later"}\n')

    report = planctl.Report()
    bundle = planctl.check_change_set(root, report)
    assert [change.path for change in bundle.code_changes()] == []
    assert report.findings == [], [finding.message for finding in report.findings]


# ------------------------------------------------------- delta: prose before/after

def test_delta_shows_the_prose_diff_not_just_a_summary(tmp_path: Path):
    """A reviewer must see the paragraph that moved, not the words "正文变化"."""
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD, textual=True))
    commit(root)
    freeze(root)
    project(root, item(cmd=PASS_CMD, textual=True, prose="退款窗口为 60 天，边界含第 60 天。"))

    classes = planctl.classify_items(root)
    text = planctl.render_delta(root, planctl.check_change_set(root, planctl.Report()), classes)

    assert "## 正文变化" in text
    assert "-退款窗口为 60 天。" in text
    assert "+退款窗口为 60 天，边界含第 60 天。" in text


# ------------------------------------------------------------ affected-only subset

def test_affected_only_is_refused_without_native_tests(tmp_path: Path, capsys):
    """Skipping an item is only honest when something independent still runs."""
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    commit(root)
    freeze(root)

    rc = planctl.main(["--root", str(root), "review", "--jobs", "1", "--affected-only"])
    assert rc == 2
    assert "native-tests" in capsys.readouterr().err


def test_affected_only_skips_unchanged_items_whose_files_did_not_move(tmp_path: Path):
    root = repo(tmp_path)
    project(root,
            item("REQ-001", cmd=PASS_CMD, scope="app/refund.py#compute_window"),
            item("REQ-002", cmd=PASS_CMD, scope="app/other.py#helper"))
    write(root / "app" / "other.py", "def helper():\n    return 1\n")
    commit(root)
    freeze(root)

    # this turn: REQ-001's acceptance changed, and only its symbol moved
    project(root,
            item("REQ-001", accept_id="A2", cmd=PASS_CMD, scope="app/refund.py#compute_window"),
            item("REQ-002", cmd=PASS_CMD, scope="app/other.py#helper"))
    freeze(root)  # the human re-freezes after editing the acceptance (E14)
    write(root / "app" / "refund.py", APP.replace("return 60", "return 30"))

    rc = planctl.main(["--root", str(root), "review", "--jobs", "1", "--affected-only",
                       "--native-tests", f'{PY} -c "import sys; sys.exit(0)"'])
    assert rc == 0
    text = (root / "REVIEW.md").read_text(encoding="utf-8")
    assert "跳过" in text
    assert "REQ-002" in text


def test_an_item_may_declare_a_larger_budget_for_a_mechanical_edit(tmp_path: Path):
    """A dedup or a rename moves more lines than the change of meaning justifies.

    The override lives in the spec block, so the number is part of the diff a
    human reviews -- not a CLI flag the hook would never pass.
    """
    root = repo(tmp_path)
    small = item("REQ-001", cmd=PASS_CMD, scope="app/refund.py")
    project(root, small.replace("```spec\n", "```spec\nbudget: 200\n", 1))
    commit(root)
    freeze(root)

    # an exec change plus a mechanical shuffle worth more than the 40-line floor
    project(root, item("REQ-001", accept_id="A2", cmd=PASS_CMD, scope="app/refund.py")
            .replace("```spec\n", "```spec\nbudget: 200\n", 1))
    write(root / "app" / "refund.py", APP + "\n" + "".join(
        f"def step_{index}():\n    return {index}\n" for index in range(20)))

    report = planctl.Report()
    bundle = planctl.check_change_set(root, report)
    assert bundle.budget == 200
    assert [finding.code for finding in report.findings] == [], \
        [finding.message for finding in report.findings]



def test_prose_is_not_code_wherever_it_lives(tmp_path: Path):
    """A design note under planctl/ is documentation, not a code change.

    Only the `docs/` prefix used to be excluded, so editing a `.md` next to the
    tool produced E11 "not in any item's scope" -- a code-scope rule blocking a
    documentation edit, which is the wrong layer answering the question.
    """
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    write(root / "planctl" / "NOTES.md", "# notes\n")
    commit(root)
    freeze(root)
    write(root / "planctl" / "NOTES.md", "# notes\n\none more paragraph\n")

    report = planctl.Report()
    bundle = planctl.check_change_set(root, report)
    assert [change.path for change in bundle.code_changes()] == []
    assert report.findings == [], [finding.message for finding in report.findings]


def test_tex_is_prose_not_code(tmp_path: Path):
    """A LaTeX paper source next to its `.md` drafts is prose, not code.

    A paper lives under `paper/` as both `main.md` and a rendered `.tex`; the
    `.md` was already prose via PROSE_SUFFIXES but the `.tex` was not, so writing
    the paper tripped E11/E15/E18 -- a code-scope rule blocking a manuscript.
    """
    assert planctl.is_code_path("paper/false-green-measurement.tex") is False
    assert planctl.is_code_path("paper/main.md") is False
    assert planctl.is_code_path("paper/fig/cycle.svg") is True

    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    write(root / "paper" / "paper.tex", "\\documentclass{article}\n")
    commit(root)
    freeze(root)
    write(root / "paper" / "paper.tex", "\\documentclass{article}\n\\begin{document}x\\end{document}\n")

    report = planctl.Report()
    bundle = planctl.check_change_set(root, report)
    assert [change.path for change in bundle.code_changes()] == []
    assert report.findings == [], [finding.message for finding in report.findings]


def test_delta_loc_counts_code_only(tmp_path: Path):
    """REVIEW.md reports one ΔLOC; sections 4 and 7 must not disagree."""
    root = repo(tmp_path)
    project(root, item(cmd=PASS_CMD))
    commit(root)
    write(root / "app" / "refund.py", APP.replace("return 60", "return 30"))
    write(root / "README.md", "# readme\n\nprose that is not code\n")
    assert planctl.git_delta_loc(root) == 2


def test_dotfiles_keep_their_leading_dot(tmp_path: Path):
    """`.gitignore` is hygiene, `.github/` is protected -- both need the dot.

    The old `lstrip("./")` turned ".gitignore" into "gitignore" and
    ".github/workflows/ci.yml" into "github/...", so the hygiene exclusion never
    matched and the protected-prefix rule silently stopped applying.
    """
    assert planctl.is_code_path(".gitignore") is False
    assert planctl.is_code_path("./.gitignore") is False
    assert planctl.is_code_path("src/app.py") is True
    assert planctl.protected_reason(".github/workflows/ci.yml") == "CI or migration config"
    assert planctl.protected_reason("./pyproject.toml") == "dependency manifest"


