# AIplatform 架构变更对照

**一次较大的真实项目变更暴露了「AI 宣告完成，实际无法入库」的案例。** 在正式配对中，两组都拿到了同一套架构验收，Spec Kit 和 Spec Kit 加 Specripple 均通过。只给简述和旧测试的探索组主动补了测试，但测试替身没有覆盖真实数据库里两把锁相互冲突的问题。

## 任务与设置

将行业资讯抓取、翻译和入库从 FastAPI 启动流程迁到独立 Compose Worker。API 继续提供既有列表与详情。Worker 沿用启动即同步、北京时间 08:00 和失败后重试的行为。多个 Worker 同时启动时，重叠批次只允许一次抓取、翻译和入库，异常或取消后应能继续同步。

从与前序小需求实验相同的 AIplatform 提交 `432471ab` 克隆。WorkBuddy CLI 用 GLM-5.3-Flash 与仓库中的 Spec Kit 先生成一套共享规格、计划、任务及验收。两组均执行 `speckit-implement`，各收到一次相同范围的公开测试反馈。B 组额外用 Specripple 0.6.0 核对冻结的四条验收命令。探索组是独立的单次运行，从同一提交只收到简述和原项目测试，自行生成规格、编写测试并实现，提交后由调度器跑测试。 [实验协议](../PROTOCOL.md) · [共享规格](shared/specs/001-news-worker/spec.md) · [允许的验收命令](approved-inputs.json)

## 正式配对

| 验收 | 原版 | A · Spec Kit | B · Spec Kit ＋ Specripple |
| --- | ---: | ---: | ---: |
| 旧后端回归 | 34/34 | 34/34 | 34/34 |
| 旧前端回归 | 5/5 | 5/5 | 5/5 |
| Compose 配置校验 | 通过 | 通过 | 通过 |
| AI 写的新架构验收 | 1/6 | 6/6 | 6/6 |
| 预先写定的独立验收 | 1/8 | 8/8 | 8/8 |
| 追加的真实 PostgreSQL 检查 | 0/2 | 2/2 | 2/2 |
| 正常放行 | — | 放行 | 放行 |

两组把同一把事务级锁移到抓取之前，在同一会话中完成抓取、翻译、入库和提交。两组均报告 DONE，首轮和复查的公开检查均通过。共享测试、批准的验收配置及基线没有漂移。 [A 公开验收](checks/A/final.json) · [B 公开验收](checks/B/final.json) · [A 独立验收](reviewer/A/scores.json) · [B 独立验收](reviewer/B/scores.json)

PostgreSQL 16.6 在临时目录和本机回环端口运行。以离线返回数据替代 RSS 和翻译。在真正的连接池与事务上，原版并发双调用分别返回 1 和 1，抓取两次。两组改造版分别返回 1 和 0，抓取一次，后续刷新保留单条资讯。取消时锁会释放，下一批能够写入。 [原版数据库记录](postgres/shared.txt) · [A 数据库记录](postgres/A.txt) · [B 数据库记录](postgres/B.txt) · [数据库测试](../reviewer/test_news_postgres.py)

## 探索组自然遗漏

WorkBuddy 宣告 DONE，旧后端 34/34、旧前端 5/5 和 Compose 配置检查都通过。它实际新增了 6 项测试，其中 3 项通过，另 3 项的会话替身使用了无法直接用于 `async with` 的异步 mock。持锁测试直接替换完整同步函数，无法观测该函数内部另一次取锁。 [完成声明](cli/natural/implement.json) · [公开结果](checks/natural/final.json) · [模型编写的测试](checks/natural/backend/tests/test_industry_news_worker.py)

探索版用第一个数据库连接持有会话级锁，又用第二个连接尝试获取同一个键的事务级锁。第一个连接一直等同步函数返回才释放锁，第二个连接因此抢不到锁并直接返回 0。真实 PostgreSQL 中发生了 **抓取 1 次、入库 0 次**，取消后的下一批也返回 0，追加的两项真实数据库用例均失败。冻结的 8 项独立验收中，4 项进程、部署和路由检查通过，其余 4 项的替身没有实现探索版使用的 `engine.connect()` 路径。关于同步能否实际入库，以真实 PostgreSQL 的结果为准。 [独立验收记录](reviewer/natural/scores.json) · [真实数据库记录](postgres/natural.txt)

## 人为省略新架构验收

在未改造的原版上，从批准的四条命令中移除新架构验收。剩余后端回归、前端回归和 Compose 配置检查均返回成功。Specripple 也执行了同一组剩余检查，因缺少已冻结的命令而拒绝放行。该操作由研究者人为加入，和正常交付分别计数。 [压力检查明细](stress/narrowed.json)

## 小型需求变更与架构变更的对照

**小型变更的正常交付。** 在三项小型需求变更中，模型使用 Spec Kit 把新要求写入规格和测试，再根据测试反馈修正实现。共享测试的两组在新行为上均为 12/16，旧行为均为 5/6，放行结果也一致。AIplatform 的局部指标变更中，两组都补测了新指标，并通过 9/9 项独立测试与 4/4 项浏览器业务检查。这表明模型能处理部分新规则与旧行为之间的冲突，仍可能漏掉旧行为或新需求的边界。当两组都执行同一套验收时，本轮未观察到 Specripple 带来的额外完成质量收益。 [小型需求变更](../../补充实验-Spec%20Kit需求变更验收/results/REPORT.md) · [AIplatform 局部变更](../../补充实验-AIplatform真实项目/results/REPORT.md)

**跨模块架构变更的验收约束。** 两组在正常交付中均通过独立验收。研究者省略已约定的新架构测试时，本实验中 Spec Kit 流程的普通验收把剩余检查全绿判为通过。Specripple 核对冻结的命令清单，发现缺项并拒绝放行。探索组的数据库锁冲突由真实 PostgreSQL 测试发现，体现了跨组件验收覆盖的重要性。 [架构变更压力检查](stress/narrowed.json) · [探索组真实数据库记录](postgres/natural.txt)

**待验证的规模假设。** 随着变更跨越更多模块、进程和验收命令，执行时更可能漏跑关键检查，Specripple 的价值可能更容易体现。直接触发拦截的是已约定的检查被省略，小任务的人为缩窄验收也曾触发该机制。当前样本仍无法估计任务规模对自然漏跑率或完成质量的影响。 [局部变更压力检查](../../补充实验-AIplatform真实项目/results/stress/command-narrowing.json)

## 验证环境

Compose 用 `config --no-interpolate --quiet` 检查配置，未启动整套容器。现有的两项 SQLite 写入测试在原版会因 PostgreSQL 的大整数自增列触发约束错误。所有组统一在测试 DDL 中使用 SQLite 的对应类型，生产模型和既有测试源文件保持原样。 [SQLite 测试适配](../news_sqlite_compat.py)
