"""Tests for planctl's mechanical invariants."""

from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import planctl  # noqa: E402

TODAY = dt.date.today().isoformat()


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def topic_doc(root: Path, topic: str = "refund", version: int = 1, updated: str = TODAY, targets: str = "") -> Path:
    path = root / "docs" / "plans" / f"{topic}.md"
    write(
        path,
        f"""---
kind: topic
topic: {topic}
status: active
version: {version}
updated: {updated}
targets: [{targets}]
merged_from: []
---
# {topic}

## 现行结论

30 天。
""",
    )
    return path


def archive_doc(root: Path, name: str, superseded_by: str, status: str = "superseded", topic: str = "refund") -> Path:
    path = root / "docs" / "plans" / "archive" / f"{name}.md"
    write(
        path,
        f"""---
kind: topic
topic: {topic}
status: {status}
version: 1
updated: 2026-09-01
superseded_by: {superseded_by}
superseded_at: 2026-09-30
---
# {name}

旧方案。
""",
    )
    return path


def codes(report: planctl.Report) -> set[str]:
    return {f.code for f in report.findings}


def test_pileup_without_frontmatter_is_an_error(tmp_path: Path):
    write(tmp_path / "docs/plans/a.md", "# 计划 A\n")
    write(tmp_path / "docs/plans/b.md", "# 计划 B\n")
    report = planctl.check(tmp_path)
    assert len(report.errors) == 2
    assert "E1" in codes(report)


def test_duplicate_topic_is_an_error(tmp_path: Path):
    topic_doc(tmp_path)
    write(
        tmp_path / "docs/plans/refund-old.md",
        f"---\nkind: topic\ntopic: refund\nstatus: active\nversion: 1\nupdated: {TODAY}\ntargets: []\n---\n# 另一份\n",
    )
    report = planctl.check(tmp_path)
    assert any(f.code == "E1" and "2 active documents" in f.message for f in report.errors)


def test_archive_without_superseded_by_fails(tmp_path: Path):
    topic_doc(tmp_path)
    path = tmp_path / "docs/plans/archive/old.md"
    write(path, f"---\nkind: topic\ntopic: refund\nstatus: superseded\nversion: 1\nupdated: 2026-09-01\nsuperseded_at: 2026-09-30\n---\n# old\n")
    report = planctl.check(tmp_path)
    assert any(f.code == "E2" and "superseded_by" in f.message for f in report.errors)


def test_dangling_superseded_by_fails(tmp_path: Path):
    topic_doc(tmp_path)
    archive_doc(tmp_path, "old", "docs/plans/nope.md")
    report = planctl.check(tmp_path)
    assert "E3" in codes(report)


def test_supersede_cycle_fails(tmp_path: Path):
    topic_doc(tmp_path)
    archive_doc(tmp_path, "a", "docs/plans/archive/b.md")
    archive_doc(tmp_path, "b", "docs/plans/archive/a.md")
    report = planctl.check(tmp_path)
    assert "E4" in codes(report)


def test_reference_to_archived_doc_fails(tmp_path: Path):
    topic_doc(tmp_path)
    archive_doc(tmp_path, "old", "docs/plans/refund.md")
    write(tmp_path / "app/refund.py", "# 见 docs/plans/archive/old.md\n")
    report = planctl.check(tmp_path)
    assert any(f.code == "E6" and f.where.startswith("app/refund.py:") for f in report.errors)


def test_reference_to_missing_plan_fails(tmp_path: Path):
    topic_doc(tmp_path)
    write(tmp_path / "README.md", "规则见 docs/plans/gone.md\n")
    report = planctl.check(tmp_path)
    assert any(f.code == "E7" for f in report.errors)


def test_reference_to_moved_document_is_an_error(tmp_path: Path):
    topic_doc(tmp_path)
    write(tmp_path / "old/plan.md", "# old\n")
    planctl.record_move(tmp_path, "old/plan.md", "docs/plans/refund.md")
    write(tmp_path / "README.md", "规则见 old/plan.md\n")
    report = planctl.check(tmp_path)
    assert any(f.code == "E8" and f.where.startswith("README.md:") for f in report.errors)


def test_task_with_unknown_topic_fails(tmp_path: Path):
    topic_doc(tmp_path)
    write(
        tmp_path / "docs/plans/tasks/T-1.md",
        f"---\nkind: task\ntask: T-1\ntopic: nowhere\nstatus: active\nopened: {TODAY}\ntargets: []\n---\n# t\n",
    )
    report = planctl.check(tmp_path)
    assert "E5" in codes(report)


def test_similar_topic_names_warn(tmp_path: Path):
    topic_doc(tmp_path, topic="refund")
    topic_doc(tmp_path, topic="refund-window")
    report = planctl.check(tmp_path)
    assert any(f.code == "W3" for f in report.warnings)




def test_relative_link_to_moved_document_is_an_error(tmp_path: Path):
    topic_doc(tmp_path)
    write(tmp_path / "pkg/docs/roadmap.md", "# roadmap\n")
    planctl.record_move(tmp_path, "pkg/docs/roadmap.md", "docs/plans/refund.md")
    write(tmp_path / "pkg/README.md", "见 [路线图](docs/roadmap.md)\n")
    report = planctl.check(tmp_path)
    assert any(f.code == "E8" and f.where.startswith("pkg/README.md:") for f in report.errors)


def test_allow_marker_excuses_a_historical_reference(tmp_path: Path):
    topic_doc(tmp_path)
    archive_doc(tmp_path, "old", "docs/plans/refund.md")
    body = (
        "---\nkind: topic\ntopic: log\nstatus: active\nversion: 1\n"
        f"updated: {TODAY}\ntargets: []\nmerged_from: []\n---\n"
        "# log\n\n"
        "- 历史原文：见 docs/plans/archive/old.md <!-- planctl:allow 记录 2026-09 原文 -->\n"
    )
    write(tmp_path / "docs/plans/log.md", body)
    report = planctl.check(tmp_path)
    assert not any(f.code == "E6" for f in report.errors)


def test_allow_marker_only_excuses_its_own_line(tmp_path: Path):
    topic_doc(tmp_path)
    archive_doc(tmp_path, "old", "docs/plans/refund.md")
    write(tmp_path / "app/refund.py", "# planctl:allow 历史\n# 见 docs/plans/archive/old.md\n")
    report = planctl.check(tmp_path)
    assert any(f.code == "E6" for f in report.errors)


def test_broken_link_inside_plan_document_warns(tmp_path: Path):
    write(
        tmp_path / "docs/plans/refund.md",
        f"---\nkind: topic\ntopic: refund\nstatus: active\nversion: 1\nupdated: {TODAY}\ntargets: []\nmerged_from: []\n---\n"
        "# refund\n\n见 [旧文档](archive/nope.md)。\n",
    )
    report = planctl.check(tmp_path)
    assert any(f.code == "W4" for f in report.warnings)
    assert not report.errors


def test_old_open_task_warns(tmp_path: Path):
    topic_doc(tmp_path)
    write(
        tmp_path / "docs/plans/tasks/T-old.md",
        "---\nkind: task\ntask: T-old\ntopic: refund\nstatus: active\nopened: 2020-01-01\ntargets: []\n---\n# t\n",
    )
    report = planctl.check(tmp_path)
    assert any(f.code == "W1" for f in report.warnings)
    assert not report.errors


def test_drift_warning_when_target_changed_after_update(tmp_path: Path):
    if subprocess.run(["git", "--version"], capture_output=True).returncode != 0:
        pytest.skip("git not available")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.email", "t@t"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=tmp_path, check=True)
    write(tmp_path / "app/refund.py", "x = 1\n")
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=tmp_path, check=True)
    topic_doc(tmp_path, updated="2020-01-01", targets="app/refund.py")
    report = planctl.check(tmp_path)
    assert any(f.code == "W2" for f in report.warnings)


def test_close_merged_bumps_version_and_archives(tmp_path: Path, capsys):
    topic_doc(tmp_path)
    planctl.main(["--root", str(tmp_path), "new-task", "--topic", "refund", "--task", "T-1", "--targets", "app/refund.py"])
    task = tmp_path / "docs/plans/tasks/T-1.md"
    text = task.read_text(encoding="utf-8").replace("（收工时必须写：实际做了什么、和计划的偏差）", "已完成，无偏差。")
    task.write_text(text, encoding="utf-8")
    assert planctl.main(["--root", str(tmp_path), "close", "--task", "T-1", "--outcome", "merged", "--summary", "统一 30 天"]) == 0
    topic = (tmp_path / "docs/plans/refund.md").read_text(encoding="utf-8")
    assert "version: 2" in topic
    assert "T-1" in topic
    archived = (tmp_path / "docs/plans/archive/T-1.md").read_text(encoding="utf-8")
    assert "status: closed" in archived
    assert "superseded_by: docs/plans/refund.md" in archived
    assert not task.exists()
    assert planctl.check(tmp_path).errors == []


def test_close_writes_into_the_changelog_section(tmp_path: Path):
    doc = (
        "---\n"
        "kind: topic\n"
        "topic: refund\n"
        "status: active\n"
        "version: 1\n"
        f"updated: {TODAY}\n"
        "targets: []\n"
        "merged_from: []\n"
        "---\n"
        "# refund\n\n"
        "## 现行结论\n\n30 天。\n\n"
        "## 变更记录\n\n- 旧条目\n\n"
        "## 备注\n\n别的说明。\n"
    )
    write(tmp_path / "docs/plans/refund.md", doc)
    planctl.main(["--root", str(tmp_path), "new-task", "--topic", "refund", "--task", "T-9"])
    task = tmp_path / "docs/plans/tasks/T-9.md"
    task.write_text(
        task.read_text(encoding="utf-8").replace("（收工时必须写：实际做了什么、和计划的偏差）", "做完了。"),
        encoding="utf-8",
    )
    planctl.main(["--root", str(tmp_path), "close", "--task", "T-9", "--outcome", "merged", "--summary", "新条目"])
    text = (tmp_path / "docs/plans/refund.md").read_text(encoding="utf-8")
    assert text.index("新条目") < text.index("## 备注")
    assert text.index("- 旧条目") < text.index("新条目")


def test_close_rolls_back_if_a_later_write_fails(tmp_path: Path, monkeypatch):
    topic = topic_doc(tmp_path)
    planctl.main(["--root", str(tmp_path), "new-task", "--topic", "refund", "--task", "T-txn"])
    task = tmp_path / "docs/plans/tasks/T-txn.md"
    task.write_text(
        task.read_text(encoding="utf-8").replace(
            "（收工时必须写：实际做了什么、和计划的偏差）", "完成。"
        ),
        encoding="utf-8",
    )
    before = topic.read_text(encoding="utf-8")
    original = planctl.FileTxn._commit_op
    calls = {"n": 0}

    def fail_third(txn, op):
        calls["n"] += 1
        if calls["n"] == 3:
            raise OSError("injected failure after archive write")
        return original(txn, op)

    monkeypatch.setattr(planctl.FileTxn, "_commit_op", fail_third)
    with pytest.raises(OSError):
        planctl.main([
            "--root", str(tmp_path), "close", "--task", "T-txn", "--outcome", "merged",
            "--summary", "事务测试",
        ])

    assert task.exists()
    assert not (tmp_path / "docs/plans/archive/T-txn.md").exists()
    assert topic.read_text(encoding="utf-8") == before


def test_adopt_rolls_back_if_source_delete_fails(tmp_path: Path, monkeypatch):
    (tmp_path / "docs/plans").mkdir(parents=True)
    src = tmp_path / "notes" / "refund.md"
    write(src, "# draft\n\ncurrent text\n")
    original = planctl.FileTxn._commit_op
    calls = {"n": 0}

    def fail_second(txn, op):
        calls["n"] += 1
        if calls["n"] == 2:
            raise OSError("injected failure before source delete")
        return original(txn, op)

    monkeypatch.setattr(planctl.FileTxn, "_commit_op", fail_second)
    with pytest.raises(OSError):
        planctl.main([
            "--root", str(tmp_path), "adopt", "--file", "notes/refund.md",
            "--topic", "refund", "--disposition", "keep",
        ])

    assert src.exists()
    assert not (tmp_path / "docs/plans/refund.md").exists()
    assert not (tmp_path / planctl.LEDGER_NAME).exists()


def test_close_rejects_task_without_conclusion(tmp_path: Path):
    topic_doc(tmp_path)
    planctl.main(["--root", str(tmp_path), "new-task", "--topic", "refund", "--task", "T-2"])
    with pytest.raises(SystemExit):
        planctl.main(["--root", str(tmp_path), "close", "--task", "T-2", "--outcome", "merged"])


def test_close_accepts_a_conclusion_with_full_width_parentheses(tmp_path: Path):
    topic_doc(tmp_path)
    planctl.main(["--root", str(tmp_path), "new-task", "--topic", "refund", "--task", "T-3"])
    task = tmp_path / "docs/plans/tasks/T-3.md"
    task.write_text(
        task.read_text(encoding="utf-8").replace(
            "（收工时必须写：实际做了什么、和计划的偏差）",
            "已完成（含迁移脚本），无偏差。",
        ),
        encoding="utf-8",
    )
    assert planctl.main([
        "--root", str(tmp_path), "close",
        "--task", "T-3", "--outcome", "merged", "--summary", "标点不受限",
    ]) == 0
    archived = (tmp_path / "docs/plans/archive/T-3.md").read_text(encoding="utf-8")
    assert "已完成（含迁移脚本）" in archived


def test_close_rejects_task_without_a_conclusion_section(tmp_path: Path):
    topic_doc(tmp_path)
    write(
        tmp_path / "docs/plans/tasks/T-4.md",
        "---\nkind: task\ntask: T-4\ntopic: refund\nstatus: active\n"
        "opened: 2026-10-30\ntargets: []\n---\n# t\n\n## 计划\n\n做完。\n",
    )
    with pytest.raises(SystemExit):
        planctl.main(["--root", str(tmp_path), "close", "--task", "T-4", "--outcome", "merged"])


def test_close_rejects_a_leftover_template_conclusion(tmp_path: Path):
    topic_doc(tmp_path)
    planctl.main(["--root", str(tmp_path), "new-task", "--topic", "refund", "--task", "T-5"])
    task = tmp_path / "docs/plans/tasks/T-5.md"
    task.write_text(task.read_text(encoding="utf-8") + "\n已完成。\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        planctl.main(["--root", str(tmp_path), "close", "--task", "T-5", "--outcome", "merged"])


def test_close_conclusion_uses_the_heading_line_not_an_inline_mention(tmp_path: Path):
    topic_doc(tmp_path)
    write(
        tmp_path / "docs/plans/tasks/T-7.md",
        "---\nkind: task\ntask: T-7\ntopic: refund\nstatus: active\n"
        "opened: 2026-10-30\ntargets: []\n---\n# t\n\n"
        "## 计划\n\n说明：这里的 `## 结论` 只是引用。\n\n"
        "## 结论\n\n已完成（含回滚脚本）。\n",
    )
    assert planctl.main([
        "--root", str(tmp_path), "close",
        "--task", "T-7", "--outcome", "merged", "--summary", "行首标题",
    ]) == 0
    archived = (tmp_path / "docs/plans/archive/T-7.md").read_text(encoding="utf-8")
    assert "已完成（含回滚脚本）" in archived


def test_close_abandoned_does_not_need_a_conclusion(tmp_path: Path):
    topic_doc(tmp_path)
    write(
        tmp_path / "docs/plans/tasks/T-6.md",
        "---\nkind: task\ntask: T-6\ntopic: refund\nstatus: active\n"
        "opened: 2026-10-30\ntargets: []\n---\n# t\n\n## 计划\n\n放弃。\n",
    )
    assert planctl.main([
        "--root", str(tmp_path), "close",
        "--task", "T-6", "--outcome", "abandoned", "--summary", "不做",
    ]) == 0
    archived = (tmp_path / "docs/plans/archive/T-6.md").read_text(encoding="utf-8")
    assert "（未记录）" in archived


def test_new_topic_rejects_duplicate(tmp_path: Path):
    planctl.main(["--root", str(tmp_path), "init"])
    planctl.main(["--root", str(tmp_path), "new-topic", "--topic", "refund", "--targets", "app/refund.py"])
    with pytest.raises(SystemExit):
        planctl.main(["--root", str(tmp_path), "new-topic", "--topic", "refund"])


def test_adopt_refuses_to_move_a_file_out_of_an_existing_archive(tmp_path: Path):
    planctl.main(["--root", str(tmp_path), "init"])
    write(tmp_path / "pkg/docs/archive/old-plan.md", "# old plan\n")
    with pytest.raises(SystemExit) as exc:
        planctl.main([
            "--root", str(tmp_path), "adopt",
            "--file", "pkg/docs/archive/old-plan.md",
            "--topic", "pkg", "--disposition", "keep",
        ])
    assert "archive" in str(exc.value)
    assert (tmp_path / "pkg/docs/archive/old-plan.md").is_file()


def test_adopt_allows_in_place_upgrade_when_file_is_already_topic_name(tmp_path: Path):
    """Found by experiment 3: `adopt --topic x --file docs/plans/x.md` used to die
    with "already exists", forcing people to hand-write frontmatter."""
    planctl.main(["--root", str(tmp_path), "init"])
    write(tmp_path / "docs/plans/refund.md", "# refund\n\n现行结论：30 天。\n")
    assert planctl.main([
        "--root", str(tmp_path), "adopt",
        "--file", "docs/plans/refund.md",
        "--topic", "refund", "--disposition", "keep",
        "--targets", "app/refund.py",
    ]) == 0
    text = (tmp_path / "docs/plans/refund.md").read_text(encoding="utf-8")
    assert text.startswith("---")
    assert "status: active" in text
    assert "现行结论：30 天。" in text
    assert planctl.check(tmp_path).errors == []


def test_demo_after_is_green():
    report = planctl.check(ROOT / "demo" / "after")
    assert report.errors == [], [f.message for f in report.errors]


def test_demo_before_has_pileup_errors():
    report = planctl.check(ROOT / "demo" / "before")
    assert len(report.errors) == 5


# ------------------------------------------------------------------- triggers

PLANCTL = ROOT / "planctl.py"


def run_hook(root: Path, session: str = "s1", dedupe: str = "0", event: str = "Stop") -> dict | None:
    """Invoke the real hook entry point the way a lifecycle hook would."""
    payload = {"hook_event_name": event, "cwd": str(root), "session_id": session}
    env = dict(os.environ, PLANCTL_BLOCK_DEDUPE=dedupe)
    proc = subprocess.run(
        [sys.executable, str(PLANCTL), "hook"],
        input=json.dumps(payload), capture_output=True, text=True, encoding="utf-8", env=env,
    )
    out = proc.stdout.strip()
    return json.loads(out) if out else None


def loose_plan(root: Path) -> Path:
    """A plan document without frontmatter: one E1 finding, nothing else."""
    path = root / "docs" / "plans" / "legacy.md"
    write(path, "# legacy plan\n\nold notes\n")
    return path


def test_hook_creates_baseline_instead_of_blocking_existing_debt(tmp_path: Path):
    loose_plan(tmp_path)
    assert run_hook(tmp_path) is None
    baseline = json.loads((tmp_path / ".planctl-hook" / "baseline.json").read_text(encoding="utf-8"))
    assert len(baseline["known"]) == 1
    # unchanged repo: still silent, because that finding is inherited debt
    assert run_hook(tmp_path) is None


def test_hook_blocks_a_new_dangling_reference(tmp_path: Path):
    loose_plan(tmp_path)
    run_hook(tmp_path)
    write(tmp_path / "README.md", "See docs/plans/missing-thing.md for the plan.\n")
    decision = run_hook(tmp_path)
    assert decision is not None
    assert decision["decision"] == "block"
    assert decision["hookSpecificOutput"]["permissionDecision"] == "deny"
    reason = decision["reason"]
    assert "E7" in reason and "missing-thing.md" in reason
    # the inherited E1 must not be repeated at the agent
    assert "legacy.md" not in reason


def test_hook_allows_once_the_new_reference_is_fixed(tmp_path: Path):
    loose_plan(tmp_path)
    run_hook(tmp_path)
    (tmp_path / "README.md").write_text("no plan links here\n", encoding="utf-8")
    assert run_hook(tmp_path) is None


def test_hook_stops_blocking_after_the_limit_and_leaves_a_record(tmp_path: Path):
    loose_plan(tmp_path)
    run_hook(tmp_path)
    write(tmp_path / "README.md", "See docs/plans/missing-thing.md.\n")
    for _ in range(3):
        assert run_hook(tmp_path) is not None
    # fourth attempt must yield, otherwise the session can never end
    assert run_hook(tmp_path) is None
    record = (tmp_path / ".planctl-hook" / "OPEN.md").read_text(encoding="utf-8")
    assert "missing-thing.md" in record


def test_hook_dedupes_the_same_stop_fired_twice(tmp_path: Path):
    loose_plan(tmp_path)
    run_hook(tmp_path)
    write(tmp_path / "README.md", "See docs/plans/missing-thing.md.\n")
    run_hook(tmp_path, dedupe="30")
    run_hook(tmp_path, dedupe="30")
    state = json.loads((tmp_path / ".planctl-hook/sessions/s1.json").read_text(encoding="utf-8"))
    assert state["blocks"] == 1


def test_baseline_ratchet_shrinks_when_debt_is_fixed(tmp_path: Path):
    path = loose_plan(tmp_path)
    run_hook(tmp_path)
    write(path, "---\nkind: topic\ntopic: legacy\nstatus: active\nversion: 1\nupdated: %s\n---\n# legacy\n" % TODAY)
    assert run_hook(tmp_path) is None  # fixed -> baseline prunes to empty
    baseline = json.loads((tmp_path / ".planctl-hook" / "baseline.json").read_text(encoding="utf-8"))
    assert baseline["known"] == []
    # breaking it again is a NEW finding, not a standing exemption
    write(path, "# legacy plan again\n")
    assert run_hook(tmp_path) is not None


def test_hook_is_silent_in_a_repo_without_plans(tmp_path: Path):
    write(tmp_path / "README.md", "See docs/plans/whatever.md\n")
    assert run_hook(tmp_path) is None
    assert not (tmp_path / ".planctl-hook").exists()


def test_install_hooks_merges_and_preserves_existing_events(tmp_path: Path):
    loose_plan(tmp_path)
    settings = tmp_path / ".workbuddy" / "settings.json"
    write(settings, json.dumps({
        "sandbox": {"extraAllowWrite": ["/x"]},
        "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "keep"}]}]},
    }))
    assert planctl.main(["--root", str(tmp_path), "install-hooks"]) == 0

    data = json.loads(settings.read_text(encoding="utf-8"))
    assert data["sandbox"] == {"extraAllowWrite": ["/x"]}
    assert "PreToolUse" in data["hooks"]
    for event in ("Stop", "SubagentStop"):
        command = data["hooks"][event][0]["hooks"][0]["command"]
        assert "hook" in command
    assert (tmp_path / "tools" / "planctl.py").is_file()

    assert planctl.main(["--root", str(tmp_path), "install-hooks", "--uninstall"]) == 0
    data = json.loads(settings.read_text(encoding="utf-8"))
    assert set(data["hooks"]) == {"PreToolUse"}


# ------------------------------------------------------------------- triggers

PLANCTL = ROOT / "planctl.py"



# ------------------------------------------------- multiple projects per root

def test_root_without_plans_governs_the_projects_below_it(tmp_path: Path):
    """A bench/workspace root owns no plans; the projects inside it still must be checked."""
    write(tmp_path / "alpha/docs/plans/one.md", "# one\n")
    write(tmp_path / "beta/docs/plans/two.md", "# two\n")

    report = planctl.check_tree(tmp_path, check_drift=False)
    errors = [f for f in report.errors if f.code == "E1"]
    assert len(errors) == 2
    assert {f.project for f in errors} == {"alpha", "beta"}
    # ordering is part of the contract: os.walk returns whatever order the
    # filesystem prefers, so an unsorted walk reorders the report between a
    # laptop and CI (observed red on macos-latest, 2026-10-28)
    assert [f.project for f in errors] == ["alpha", "beta"]
    # the project label must reach the user, not just the dataclass
    assert "alpha::docs/plans/one.md" in planctl.finding_location(errors[0])


def test_nested_references_resolve_against_their_own_project(tmp_path: Path):
    """docs/plans/x.md inside beta means beta/docs/plans/x.md, not <root>/docs/plans/x.md."""
    write(tmp_path / "beta/docs/plans/keep.md", "---\nkind: topic\ntopic: keep\nstatus: active\nversion: 1\nupdated: %s\n---\n" % TODAY)
    write(tmp_path / "beta/README.md", "See docs/plans/keep.md for the plan.\n")

    report = planctl.check_tree(tmp_path, check_drift=False)
    assert [f for f in report.findings if f.code == "E7"] == []


def test_a_governed_root_does_not_scan_projects_below_it(tmp_path: Path):
    """Conservative rule: if the root is a project, it is the only project."""
    topic_doc(tmp_path, "refund")
    write(tmp_path / "vendor/docs/plans/unmanaged.md", "# no frontmatter, must be ignored\n")

    report = planctl.check_tree(tmp_path, check_drift=False)
    assert report.errors == []


def test_planctlignore_keeps_fixture_trees_out_of_the_reference_scan(tmp_path: Path):
    """A dangling plan reference in a declared non-live tree is not a live reference.

    Observed on 2026-10-30: the first day docs/plans existed at the repository
    root, the reference scan reported every experiment substrate and test fixture
    as a dangling plan reference. Fixtures are data, not the project's documents.
    """
    topic_doc(tmp_path)
    write(tmp_path / ".planctlignore", "# test fixtures\nfixtures/\n")
    write(tmp_path / "fixtures" / "README.md", "the old plan was docs/plans/gone.md\n")
    write(tmp_path / "README.md", "the live plan moved to docs/plans/gone.md\n")

    report = planctl.check(tmp_path, check_drift=False)
    where = {f.where for f in report.findings if f.code == "E7"}
    assert where == {"README.md:1"}, "the ignore file must only silence the fixture tree"


def test_hidden_directories_are_not_scanned(tmp_path: Path):
    """Local state -- .git, .pytest-tmp*, .workbuddy -- is not a live reference."""
    topic_doc(tmp_path)
    write(tmp_path / ".pytest-tmp-run" / "README.md", "see docs/plans/gone.md\n")
    write(tmp_path / ".workbuddy" / "notes.md", "see docs/plans/gone.md\n")

    report = planctl.check(tmp_path, check_drift=False)
    assert [f for f in report.findings if f.code == "E7"] == []


def test_discover_projects_honours_planctlignore(tmp_path: Path):
    """An ignored tree is not a project to govern, even when it owns docs/plans."""
    write(tmp_path / "fixtures" / "docs" / "plans" / "old.md", "# no frontmatter\n")
    write(tmp_path / ".planctlignore", "fixtures/\n")

    assert planctl.discover_projects(tmp_path) == []
    (tmp_path / ".planctlignore").unlink()
    assert planctl.discover_projects(tmp_path) == [tmp_path / "fixtures"]


def test_hook_stays_silent_when_no_project_exists_at_all(tmp_path: Path):
    write(tmp_path / "README.md", "just a folder with prose\n")
    assert run_hook(tmp_path) is None
    assert not (tmp_path / ".planctl-hook").exists()


def test_hook_governs_nested_projects(tmp_path: Path):
    """Installing the gate on a workspace root must not be a no-op."""
    write(tmp_path / "beta/docs/plans/one.md", "# chaos\n")
    assert run_hook(tmp_path) is None  # baseline records the inherited E1
    baseline = json.loads((tmp_path / ".planctl-hook/baseline.json").read_text(encoding="utf-8"))
    assert len(baseline["known"]) == 1

    write(tmp_path / "beta/README.md", "See docs/plans/gone.md\n")
    decision = run_hook(tmp_path)
    assert decision is not None and decision["decision"] == "block"
    assert "beta::README.md" in decision["reason"]



def test_every_invocation_leaves_a_heartbeat(tmp_path: Path):
    """Installation must be distinguishable from activation.

    On the host we deploy to the boundary is dispatched more often than the hook
    process is spawned, and the misses are silent. The heartbeat is the only way
    an operator can tell "clean repository" from "gate never ran".
    """
    topic_doc(tmp_path)  # writes a well-formed docs/plans/refund-v1.md
    assert run_hook(tmp_path) is None  # first call creates the baseline
    heartbeat = tmp_path / ".planctl-hook/heartbeat.log"
    assert heartbeat.is_file()

    write(tmp_path / "README.md", "See docs/plans/gone.md\n")
    assert run_hook(tmp_path) is not None  # this one blocks
    lines = heartbeat.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert "event=Stop" in lines[0] and "allow:baseline-created" in lines[0]
    assert "deny:new=1" in lines[1]


def test_no_heartbeat_outside_a_governed_repository(tmp_path: Path):
    """A repo that never adopted the gate stays byte-identical after a turn."""
    write(tmp_path / "README.md", "plain prose\n")
    assert run_hook(tmp_path) is None
    assert not (tmp_path / ".planctl-hook").exists()


def test_vendored_copy_matches_the_source():
    """The hook runs tools/planctl.py, so a stale copy is a silently old gate.

    This is the tool's own thesis applied to itself: the artifact that actually
    runs has to be provably the artifact that was reviewed.
    """
    repo = Path(__file__).resolve().parent.parent.parent
    source = repo / "planctl" / "planctl.py"
    vendored = repo / "tools" / "planctl.py"
    assert vendored.is_file(), "run `planctl install-hooks` to regenerate the vendored copy"
    assert vendored.read_bytes() == source.read_bytes(), (
        "tools/planctl.py is stale; copy planctl/planctl.py over it"
    )


def test_project_discovery_order_is_stable(tmp_path: Path):
    """`os.walk` order is filesystem-defined; the report must not inherit it.

    Created deliberately out of alphabetical order: on APFS (macos-latest) the
    walk returns insertion order, so this fails on an unsorted traversal while
    passing on ext4 -- which is how it went red only on macOS in CI.
    """
    for name in ("zeta", "alpha", "mike"):
        write(tmp_path / name / "docs/plans/one.md", "# x\n")
    assert [path.name for path in planctl.discover_projects(tmp_path)] == ["alpha", "mike", "zeta"]


def test_project_discovery_order_is_stable(tmp_path: Path):
    """`os.walk` order is filesystem-defined; the report must not inherit it.

    Created deliberately out of alphabetical order: on APFS (macos-latest) the
    walk returns insertion order, so this fails on an unsorted traversal while
    passing on ext4 -- which is how it went red only on macOS in CI.
    """
    for name in ("zeta", "alpha", "mike"):
        write(tmp_path / name / "docs/plans/one.md", "# x\n")
    assert [path.name for path in planctl.discover_projects(tmp_path)] == ["alpha", "mike", "zeta"]


def test_collect_probe_does_not_reuse_the_accept_basetemp():
    """pytest empties --basetemp at session start.

    Sharing the directory with the collect-only probe deletes the tree the real
    run is using, which shows up as one session error in an otherwise green
    suite -- observed as SPEC-101/A2 failing only under `review --jobs 4`.
    """
    assert planctl._probe_command(
        "pytest -q --basetemp=.pytest-tmp-spec-101 planctl/tests/test_change.py").endswith(
        "--basetemp=.pytest-tmp-spec-101-collect --collect-only -q --rootdir=."
    )
    assert planctl._probe_command("pytest -q --basetemp .pytest-tmp-x tests") == (
        "pytest -q tests --basetemp=.pytest-tmp-x-collect --collect-only -q --rootdir=."
    )
    without = planctl._probe_command("pytest -q tests")
    assert without == "pytest -q tests --collect-only -q --rootdir=."


def test_ci_runs_the_accepted_gate_and_the_native_oracle():
    """CI must consume the gates this repository added, not just the old ones.

    A flag dropped from the workflow is invisible: the job stays green while the
    gate it was supposed to enforce stops running. That is the same failure mode
    as a deleted assertion, so it gets the same treatment -- a test.
    """
    workflow = (Path(__file__).resolve().parents[2] / ".github" / "workflows" / "ci.yml").read_text(
        encoding="utf-8"
    )
    assert "--require-accepted" in workflow
    assert "--native-tests" in workflow
    assert workflow.count("python tools/planctl.py review") == 1
