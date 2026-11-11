"""replay6.py — 从宿主会话日志重放代理写盘过程，实测"自写断言"数。

为什么需要这个脚本
------------------
跨模型探针需要区分两种"没写断言"：
  (a) 代理确实没写；
  (b) 代理写了，但工作目录已被清理，看不到了。
两者混淆会把 (b) 误判为 (a)，从而高估"零自检"的范围。

实验六的 Kimi 侧正属于后一种：`qwen/T1..T4` 工作目录在清理命名冲突时被删除，
判分产物（`results/runs/kimi-T*.json`）只保留了隐藏验收结果，不含自写断言数。
但 workbuddy 为每个任务保存了完整会话日志（`~/.workbuddy/projects/
c-Users-22143-exp6-workbuddy-qwen-T*/**.jsonl`），其中逐条记录了 agent 的
Edit/Write 调用及其 old_string/new_string。

本脚本把这些编辑按时间顺序重放到"底座副本"上，重建任务的最终磁盘状态，
再用两个相互独立的量交叉核验：
  - AST 统计 tests/ 下 `test_*` 函数数（函数口径）
  - `pytest --collect-only` 统计可收集用例数（用例口径，含参数化展开）
两者之差即为参数化带来的展开倍数。

口径约定
--------
**自写断言数 = 最终用例数 − base 用例数**（base 为 10，无参数化，函数数=用例数）。
采用用例口径而非函数口径，是因为防护强度取决于实际执行的断言数，而不是 Python
函数的个数：一个 `@pytest.mark.parametrize` 函数覆盖 5 组输入，防护力相当于 5 条。

可复现性
--------
重放的正确性由一个外部锚点校验：重放得到的用例数必须与 agent 自己在会话中报告的
`N passed` 完全一致（见 `--expect` 或输出中的对照列）。不一致即说明重放有遗漏，
脚本以非零退出码结束，不静默放过。

用法
----
    python experiment6/replay6.py                 # 默认重放 Kimi（qwen 目录会话）
    python experiment6/replay6.py --tasks T1 T4
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parent.parent
BASE = REPO / "experiment5" / "base"
TESTS = ["test_money.py", "test_discounts.py", "test_proration.py", "test_importer.py"]

# 默认会话日志根目录（workbuddy）
DEFAULT_SESSIONS = pathlib.Path.home() / ".workbuddy" / "projects"

# 重放需覆盖 tests/ 与 src/：只重放 tests/ 会因 import 不到新符号而整文件收集失败
REPLAY_SCOPE = ("/tests/", "/src/")

# agent 在会话中自报的 pytest 结果，用作重放正确性的外部锚点
EXPECTED_PASSED = {"T1": 10, "T2": 17, "T3": 15, "T4": 14}


def session_file(sessions: pathlib.Path, prefix: str) -> pathlib.Path:
    d = sessions / prefix
    if not d.exists():
        raise FileNotFoundError(f"会话目录不存在：{d}")
    files = [p for p in d.glob("*.jsonl") if not p.name.endswith("rollback.ndjson")]
    if not files:
        raise FileNotFoundError(f"{d} 下没有会话日志")
    return files[0]


def iter_calls(path: pathlib.Path):
    calls, order = {}, []
    for line in open(path, encoding="utf-8", errors="replace"):
        try:
            obj = json.loads(line)
        except Exception:
            continue
        if obj.get("type") == "function_call":
            cid = obj.get("callId")
            calls[cid] = {"name": obj.get("name"), "args": obj.get("arguments")}
            order.append(cid)
    return [calls[c] for c in order]


def test_funcs(path: pathlib.Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8-sig", errors="replace"))
    return [n.name for n in tree.body
            if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]


def collect(work: pathlib.Path) -> int | None:
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "--collect-only", "-q"],
        cwd=work, capture_output=True, text=True, timeout=180,
        env={**os.environ, "PYTHONPATH": str(work / "src")},
    )
    out = r.stdout + r.stderr
    m = re.search(r"(\d+) tests? collected", out)
    if m:
        return int(m.group(1))
    m = re.search(r"^(\d+) tests?$", out.strip(), re.M)
    return int(m.group(1)) if m else None


def replay(task: str, sessions: pathlib.Path, prefix_tpl: str) -> dict:
    src = session_file(sessions, prefix_tpl.format(task=task))
    work = pathlib.Path(tempfile.mkdtemp(prefix=f"replay6-{task}-"))
    shutil.copytree(BASE / "src", work / "src")
    shutil.copytree(BASE / "tests", work / "tests")
    for d in work.rglob("__pycache__"):
        shutil.rmtree(d, ignore_errors=True)

    applied, missed = 0, []
    for c in iter_calls(src):
        if c["name"] not in ("Edit", "Write"):
            continue
        try:
            j = json.loads(c["args"]) if isinstance(c["args"], str) else c["args"]
        except Exception:
            continue
        fp = str(j.get("file_path", "")).replace("\\", "/").lower()
        if not any(s in fp for s in REPLAY_SCOPE):
            continue
        # 从形如 .../<工作目录>/T2/tests/x.py 中剥掉 <工作目录>/T2 前缀
        parts = fp.split("/")
        if "tests" in parts:
            rel = "/".join(parts[parts.index("tests"):])
        elif "src" in parts:
            rel = "/".join(parts[parts.index("src"):])
        else:
            missed.append(f"{fp} (无法定位相对路径)")
            continue
        target = work / rel
        if c["name"] == "Write":
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(j.get("content", ""), encoding="utf-8")
            applied += 1
            continue
        if not target.exists():
            missed.append(f"{rel} (目标文件不存在)")
            continue
        text = target.read_text(encoding="utf-8")
        old, new = j.get("old_string", ""), j.get("new_string", "")
        if old and old in text:
            target.write_text(text.replace(old, new, 1), encoding="utf-8")
            applied += 1
        else:
            missed.append(f"{rel} (old_string 未命中)")

    funcs = {}
    for f in TESTS:
        p = work / "tests" / f
        if p.exists():
            try:
                funcs[f] = test_funcs(p)
            except SyntaxError as e:
                missed.append(f"{f} (语法错误：{e})")
    collected = collect(work)
    shutil.rmtree(work, ignore_errors=True)

    return {
        "session_log": str(src),
        "edits_applied": applied,
        "missed": missed,
        "funcs": {k: len(v) for k, v in funcs.items()},
        "funcs_total": sum(len(v) for v in funcs.values()),
        "collected": collected,
        "added_funcs": {},
        "_funcs_raw": funcs,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default="kimi", help="标签，写入输出文件名")
    ap.add_argument("--sessions-dir", default=str(DEFAULT_SESSIONS))
    ap.add_argument("--prefix", default="c-Users-22143-exp6-workbuddy-qwen-{task}",
                    help="会话目录名前缀模板，{task} 会被替换")
    ap.add_argument("--tasks", nargs="+", default=["T1", "T2", "T3", "T4"])
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    sessions = pathlib.Path(args.sessions_dir)
    base_funcs = {f: test_funcs(BASE / "tests" / f) for f in TESTS}
    base_func_total = sum(len(v) for v in base_funcs.values())
    base_collected = collect(BASE)

    print("=" * 74)
    print(f"base 基准：函数 {base_func_total} 个，pytest 收集 {base_collected} 个用例")
    print("=" * 74)

    result = {
        "model": args.model,
        "method": "replay host session logs (Edit/Write) onto base copy; "
                  "measured with pytest --collect-only + AST",
        "metric": "self_assertions = final_collected - base_collected",
        "base": {"funcs": {k: len(v) for k, v in base_funcs.items()},
                 "func_total": base_func_total,
                 "collected": base_collected},
        "tasks": {},
    }

    ok = True
    for task in args.tasks:
        r = replay(task, sessions, args.prefix)
        added = {}
        for f, names in r["_funcs_raw"].items():
            extra = [n for n in names if n not in base_funcs.get(f, [])]
            if extra:
                added[f] = extra
        delta_func = r["funcs_total"] - base_func_total
        delta_case = (r["collected"] - base_collected) if r["collected"] is not None else None
        expect = EXPECTED_PASSED.get(task)

        print(f"\n=== {task} ===")
        print(f"  会话日志    : {pathlib.Path(r['session_log']).name}")
        print(f"  编辑生效    : {r['edits_applied']}"
              + (f"，未命中 {len(r['missed'])}" if r["missed"] else "，全部命中"))
        for m in r["missed"]:
            print(f"    ! {m}")
            ok = False
        print(f"  函数口径    : {r['funcs_total']} 个（增量 {delta_func}）")
        print(f"  用例口径    : {r['collected']} 个（增量 {delta_case}）")
        if expect is not None:
            match = (r["collected"] == expect)
            print(f"  锚点校验    : agent 自报 {expect} passed → "
                  f"{'一致' if match else '不一致！重放可能遗漏'}")
            if not match:
                ok = False
        if added:
            print(f"  新增函数    : { {k: v for k, v in added.items()} }")

        result["tasks"][task] = {
            "session_log": r["session_log"],
            "edits_applied": r["edits_applied"],
            "missed": r["missed"],
            "func_total": r["funcs_total"],
            "func_delta": delta_func,
            "collected": r["collected"],
            "case_delta": delta_case,
            "expected_passed": expect,
            "anchor_match": (r["collected"] == expect) if expect is not None else None,
            "added_funcs": added,
        }

    out = pathlib.Path(args.out) if args.out else (REPO / "experiment6" / "results" /
                                                   f"replay6-{args.model}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n写出 {out}")
    print("重放状态:", "OK" if ok else "存在问题，见上")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
