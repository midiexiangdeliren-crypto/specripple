---
kind: topic
topic: release-license
status: active
version: 3
updated: 2026-11-11
targets: [pyproject.toml, README.md, CHANGELOG.md, LICENSE, tests/test_release_state.py]
merged_from: [T-2026-10-30-release-license]
---
# release-license

## 现行结论

仓库以 MIT 许可发布：根目录 `LICENSE` 是 MIT 全文，`pyproject.toml` 的 `license = "MIT"`、
README 的许可证说明与 `tests/test_release_state.py` 的断言保持一致。版本事实仍由该测试
钉住 pyproject / uv.lock / CHANGELOG 三处一致；许可证声明缺失或与 LICENSE 不符时测试变红。

## 变更记录

- 2026-10-30 v1：建立主题文档。
- 2026-10-30 v2：MIT LICENSE 与三处声明；测试红转绿；wheel 元数据确认（来自任务 T-2026-10-30-release-license）
- 2026-11-11 v3：复核 W2 漂移——README/CHANGELOG 在 11-03 因 P6–P9 记录更新、pyproject/LICENSE/测试在 10-31 随 MIT 落地；三处声明一致仍由 `tests/test_release_state.py` 钉住，结论未变
