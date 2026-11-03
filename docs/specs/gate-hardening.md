# gate-hardening

P3.1/P5 的产品级回归：规格结构、变更集边界、accepted 证据和 runner 都是门禁契约的一部分。
2026-11-02 由用户明确要求补齐 human-owned 规格并重新冻结。

## SPEC-501 结构层与变更层回归必须可重复执行

```spec
id: SPEC-501
status: active
owner: human
budget: 600
scope:
  - planctl/tests/test_spec.py
accept:
  - id: A1
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-501 planctl/tests/test_spec.py
    expect: rc0
```

这条条目锁定 E9 的 fenced `id` 一致性、未跟踪文件进入 E11/E15、空/二进制文件不被 ΔLOC=0
漏过，以及文件级 scope 对新文件的授权。对应实现的主体在 `planctl/planctl.py`，由 SPEC-101
的文件级 scope 授权；本条目负责独立可重跑的回归面。
