# i18n fallback 行为

- 日期：2026-07-19
- 状态：active
- targets: src/humanize/i18n.py

## 目标

当 locale 资源缺失时，回退到英文而不是抛异常。

## 决策

- 回退链：请求 locale -> 语言前缀 -> en。
- 回退时在 stderr 打一次 warning（每个 locale 只打一次）。
