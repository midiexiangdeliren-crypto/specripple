---
kind: topic
topic: paper-literature
status: active
version: 1
updated: 2026-10-09
targets: []
merged_from: []
---
# 需求变更驱动的多工件自动对齐 —— 30 篇 SCI 期刊论文分级导读

面向毕业设计选题（变更传播 + 双层冲突检出 + 对话消解）　整理日期 2026 年 9 月 17 日

本清单围绕课题设想：在 AI 编程工作流中，规格（spec）、计划（plan）、任务（tasks）、宪法（constitution）等工件先行生成，后续变更只修改需求文档，受影响的多工件与代码自动对齐更新；不合理或冲突的变更通过与用户多轮对话消解。共收录 30 篇 SCI（SCIE）来源期刊论文，全部为期刊论文，无会议论文混入。

与小组《自动化 Spec 与 AI 编程工作流 30 篇论文导读》（D01–D30，面向旧方向"自适应任务分流"）的关系：本清单复用其中 22 篇期刊论文（21 篇沿用其 SCIE 核验结论，第 30 篇按 Elsevier IST 期刊为 SCIE 处理并建议复核），并按新方向定向新增 8 篇（已通过 Crossref 逐篇核验 DOI 与卷期页）。原导读中的 8 篇会议论文（MetaGPT、SWE-bench 等）与 4 篇核心预印本移入附录 A，不再计入 30 篇。优先级按新方向重新评定，与原导读的 P 级不同。

## 阅读优先级

| 优先级 | 编号与数量 | 建议用途 |
| --- | --- | --- |
| P1 核心必读 | 01—10　共 10 篇 | 链接与影响分析的理论根基、检出规则、"好 Spec"定义 |
| P2 方法与实验重点 | 11—22　共 12 篇 | 传播、条目化、分类与系统组件的实现依据 |
| P3 背景补充 | 23—30　共 8 篇 | 语义地基、研究谱系与动机、低数据基线 |

最快起步顺序：01 → 09 → 05 → 08 → 07 → 06 → 10 → 02；随后读 03 与 13，理解"共演化信号"与"规划-实现两段式"如何决定传播回退层级。P1 是选题相关性优先级，不是期刊等级或论文质量排名。

## 模块对应关系（对齐研究方案 RQ1—RQ4）

| 课题模块 | 优先关联论文 | 应提取的信息 |
| --- | --- | --- |
| 条目化工件仓库与链接三通道 | 01 02 03 04 11 12 | 链接类型学、IR 方法与阈值、共演化信号、维护负担证据 |
| 影响分析双通道 | 05 07 22 | 代码级影响集技术、LLM 链接恢复、传播成本估计 |
| 变更传播策略 L0—L3 | 06 10 13 14 15 16 17 21 | 变更条目化、模板与粒度、重生成与增量修订的取舍 |
| 双层冲突检出 | 08 09 23 24 | 质量理论、规则坏味道、LLM 检出子操作拆分 |
| 对话消解器 | 10 19 | 澄清问题设计、需求质量维度、无效回答缺陷分类 |
| 复检器与独立验收 | 18 | 测试预言、自测与独立验收的区分 |
| 系统结构与定位 | 20 27 28 | 组件划分、自动化程度分级、智能体模块视角 |
| 背景与相关工作 | 25 26 29 30 | 研究谱系、真实团队痛点、补全与规划的区别 |
| 分类与低数据基线 | 15 30 | 提示组合实验、零样本分类 |

## 阅读时统一回答五个问题

一，它覆盖的是链接恢复、影响分析、变更传播、冲突检出，还是消解对话？二，工件表示是自由文本、模板条目还是结构化关系？链接靠人工、检索还是 LLM？三，变更是如何表示的（diff、条目还是目标），传播是全量重生成还是增量修订？四，评测有没有独立的变更真值与验收手段，成本是否计入返工与失败？五，它与本课题哪个模块对应，能提出什么不同机制，用哪组消融实验验证？

## P1 核心必读

### 01 需求追踪参考模型

Toward reference models for requirements traceability

P1　SCIE 期刊论文　IEEE Transactions on Software Engineering

Ramesh, B.; Jarke, M. IEEE Transactions on Software Engineering, 2001, 27(1): 58–93. DOI: 10.1109/32.895989

内容简述　基于对工业界从业者与研究者的大规模访谈，归纳出需求追踪的参考模型：识别用户、开发者、审计者等干系人，定义满足、依赖、演化、论证（rationale）等多类链接实体，并分析追踪性的组织障碍与成本收益。

值得看及如何借鉴　这是链接类型学的奠基文献。本课题"条目化工件仓库 + 链接三通道"中的演化链（evolution links）直接对应其变更类链接；对话消解记录的落盘可借鉴其 rationale links。参考模型可反过来作为链接三通道应覆盖哪些关系类型的验收清单。

适用边界　访谈年代早于 LLM 与 plan/tasks/constitution 这类现代工件集；参考模型只刻画"应该存在哪些链"，不提供任何自动化恢复机制，链接维护成本高的问题至今未解。

### 02 代码与文档间追踪链恢复

Recovering traceability links between code and documentation

P1　SCIE 期刊论文　IEEE Transactions on Software Engineering

Antoniol, G.; Canfora, G.; Casazza, G.; De Lucia, A.; et al. IEEE Transactions on Software Engineering, 2002, 28(10): 970–983. DOI: 10.1109/tse.2002.1041053

内容简述　用概率模型与潜在语义索引等词汇方法，在源码与文档之间自动恢复追踪链接，并在真实项目上评价精度与召回。

值得看及如何借鉴　词汇通道的奠基工作。其阈值选择与噪声处理经验可用于本课题链接三通道中 lexical 通道的调参；文档—代码链接是变更传播到代码层的前提。后续可读同作者的 TSE 2025 回顾文（DOI: 10.1109/tse.2025.3534027），了解二十年后该问题的演进与开放点。

适用边界　粒度到函数/类级，不处理语义漂移与重命名；精度受词汇重叠限制，单靠此通道不足以支撑多工件对齐。

### 03 用版本历史改进追踪链（TrustRay/Trustrace）

Trustrace: Mining Software Repositories to Improve the Accuracy of Requirement Traceability Links

P1　SCIE 期刊论文　IEEE Transactions on Software Engineering

Ali, N.; Guéhéneuc, Y.-G.; Antoniol, G. IEEE Transactions on Software Engineering, 2013, 39(5): 725–741. DOI: 10.1109/tse.2012.71

内容简述　挖掘版本历史中的共变更记录（同一提交中被一起修改的工件集合），将其作为隐式监督信号，显著改进信息检索方法恢复的需求追踪链的准确率。

值得看及如何借鉴　把"共演化"信号变成链接先验——本课题可为工件仓库引入"历史共同更新频率"作为链接通道之一，并在变更后优先维护这类链接；也是缺口 G2（变更后链接失效与维护）的直接相关工作与对照方法。

适用边界　依赖高质量的提交记录与版本历史；spec-first、文档优先的工作流初期没有这类数据，需要冷启动策略。

### 04 工件管理系统中的 IR 追踪恢复

Recovering traceability links in software artifact management systems using information retrieval methods

P1　SCIE 期刊论文　ACM Transactions on Software Engineering and Methodology

De Lucia, A.; Fasano, F.; Oliveto, R.; Tortora, G. ACM Transactions on Software Engineering and Methodology, 2007, 16(4): Article 13. DOI: 10.1145/1276933.1276934

内容简述　在工件管理系统中系统比较 VSM、LSI 等多种信息检索方法恢复需求—设计—代码追踪链的效果，分析阈值与剪枝策略对精度召回的影响。

值得看及如何借鉴　多种 IR 方法的控制变量比较与阈值剪枝结论，可直接搬到本课题 lexical 通道与三通道融合权重的实验设计；其"阈值过严丢链、过松引入噪声"的权衡正是本课题融合层要解决的问题。

适用边界　静态一次性恢复，不考虑增量更新与变更传播；对短文本（如任务条目）效果下降，需要粒度适配。

### 05 代码级变更影响分析综述

A survey of code-based change impact analysis techniques

P1　SCIE 期刊论文　Software Testing, Verification and Reliability

Li, B.; Sun, M.; Leung, H.; Zhang, T. Software Testing, Verification and Reliability, 2013, 23(8): 613–646. DOI: 10.1002/stvr.1475

内容简述　系统综述基于代码的变更影响分析技术：调用图、依赖图、静态与动态分析等，比较各技术的精度、召回与计算成本。

值得看及如何借鉴　证明影响分析在代码层已相当成熟，反衬本课题缺口 G1（影响分析止步需求层，未进入多工件与代码联动）的空白；其代码级影响集可作为本课题影响分析双通道中"代码通道"的底层证据来源。

适用边界　仅覆盖代码层，不覆盖需求、规格与文档工件；文献止于 2013 年，不含神经与 LLM 方法。

### 06 需求完整性检查

Improving requirements completeness: automated assistance through large language models

P1　SCIE 期刊论文　Requirements Engineering

Luitel, D.; Hassani, S.; Sabetzadeh, M. Requirements Engineering, 2024, 29: 73–95. DOI: 10.1007/s00766-024-00416-3

内容简述　利用 BERT 掩码预测发现需求文本中可能缺失的术语，并通过过滤机制降低噪声；在 PURE 数据集上模拟遗漏、检验补充建议的有效性。

值得看及如何借鉴　变更传播落笔后，可用同类"缺失术语"信号检测新增条目的信息缺口，作为冲突检出的补充通道；其构造"不完整需求"的方法可用来生成变更模拟实验集。

适用边界　词级缺口不等于业务规则缺失；方法是 BERT 预测而非对话式补全，补充建议仍需依据。

### 07 LLM 需求追踪

TraceLLM: leveraging large language models with prompt engineering for enhanced requirements traceability

P1　SCIE 期刊论文　Requirements Engineering

Alturayeif, N.; Ahmad, I.; Hassine, J. Requirements Engineering, 2026, 31: 6. DOI: 10.1007/s00766-026-00460-1

内容简述　通过提示设计与示例选择，用 LLM 识别需求与设计、测试等产物之间的追踪关系，在多个领域数据集及多种模型上检验效果与泛化能力。

值得看及如何借鉴　LLM 恢复结构化工件间链接的直接先例——本课题链接三通道中的 LLM 通道、"每项变更维护受影响任务与测试清单"都应先对照其提示策略与泛化结论；其数据集切分方式可借鉴。

适用边界　自动候选链接仍会误配；链接准确不代表相关代码已正确实现需求，还需独立验收。

### 08 需求质量统一理论

Requirements quality research: a harmonized theory, evaluation, and roadmap

P1　SCIE 期刊论文　Requirements Engineering

Frattini, J.; Montgomery, L.; Fischbach, J.; et al. Requirements Engineering, 2023, 28: 507–520. DOI: 10.1007/s00766-023-00405-y

内容简述　整合需求质量研究的核心概念，提出统一理论与评价路线图，指出仅检查写作规范不足以证明价值，必须连接需求质量与后续开发活动的实际影响。

值得看及如何借鉴　本课题一致性保持率（CRR）、"需求满足率 + 返工成本"指标体系的理论依据；回答导师与评审"什么算好 Spec、对齐带来了什么收益"时引用此框架。

适用边界　理论整合而非自动生成算法，不能把其概念框架当成已验证的机制。

### 09 需求坏味道

Rapid quality assurance with Requirements Smells

P1　SCIE 期刊论文　Journal of Systems and Software

Femmer, H.; Méndez Fernández, D.; Wagner, S.; Eder, S. Journal of Systems and Software, 2017, 123: 190–213. DOI: 10.1016/j.jss.2016.02.047

内容简述　把代码坏味道思想移植到需求文本，定义一组可轻量静态检查的需求坏味道并实现工具 Smella，在工业与教学案例中分析检测收益、误报与限制。

值得看及如何借鉴　本课题双层冲突检出的规则层直接沿用坏味道思想，并把它从单篇需求文本扩展到 spec/tasks/constitution 之间的一致性（指代漂移、未定义术语、残留 TODO 等）；作为低成本预筛查层，先于昂贵的 LLM 层运行。

适用边界　规则命中不代表需求一定错误，未命中不代表完整；坏味道只是一类质量信号。

### 10 从 issue 标题生成需求

From issue titles to requirements: an empirical study of large language models and prompt engineering strategies

P1　SCIE 期刊论文　Requirements Engineering

Paiva, G.; Canedo, E. D.; Rocha Filho, G. P. Requirements Engineering, 2026, 31: 7. DOI: 10.1007/s00766-026-00462-z

内容简述　用开源项目的简短功能请求标题生成需求，对比模型与提示策略；围绕无歧义性、可验证性和单一性评价，并以人工标注校验模型评分。

值得看及如何借鉴　"用户一句话变更请求 → 结构化变更条目"的转换环节可借鉴其输入构造；无歧义、可验证、单一三个质量维度可复用为变更条目的准入检查，不达标即触发对话消解。

适用边界　语言表述质量不等于项目级完整性或对真实意图的忠实；自动补全的细节仍需向用户确认。

## P2 方法与实验重点

### 11 IR 追踪恢复十年系统映射

Recovering from a decade: a systematic mapping of information retrieval approaches to software traceability

P2　SCIE 期刊论文　Empirical Software Engineering

Borg, M.; Runeson, P.; Ardö, A. Empirical Software Engineering, 2014, 19(6): 1565–1616. DOI: 10.1007/s10664-013-9255-y

内容简述　对 1998—2012 年基于信息检索的追踪链恢复研究做系统映射，梳理常用方法（VSM、LSI 等）、数据集、评价指标与开放问题。

值得看及如何借鉴　本课题链接通道技术选型的地图：常用方法即现成基线，开放问题清单可用于论证三通道融合的必要性；其实验报告规范可复用。

适用边界　截止 2012 年，不含神经与 LLM 方法；映射研究不提供可复现系统。

### 12 RE 与 MDD 中的追踪性综述

A survey of traceability in requirements engineering and model-driven development

P2　SCIE 期刊论文　Software &amp; Systems Modeling

Winkler, S.; von Pilgrim, J. Software &amp; Systems Modeling, 2010, 9(4): 529–565. DOI: 10.1007/s10270-009-0145-0

内容简述　统一需求工程与模型驱动开发两个社区关于追踪性的术语与维度（手动/自动、粒度、生命周期阶段），梳理维护问题与实践痛点。

值得看及如何借鉴　为"多工件对齐"提供跨工件类型的追踪性词汇表；其记录的链接维护负担证据是自动化对齐的动机素材，可写入开题与绪论。

适用边界　以模型驱动语境为主，不含生成式方法；综述不等于可复现方案。

### 13 自规划代码生成

Self-Planning Code Generation with Large Language Models

P2　SCIE 期刊论文　ACM Transactions on Software Engineering and Methodology

Jiang, X.; Dong, Y.; Wang, L.; et al. ACM Transactions on Software Engineering and Methodology, 2024, 33(7): 1–30. DOI: 10.1145/3672456

内容简述　提出"规划—实现"两阶段方法：先把用户意图转化为求解步骤，再按步骤生成代码，并在多语言基准上对照直接生成评价代码质量。

值得看及如何借鉴　spec→plan→code 的两段式正是本课题要维护的工件链结构；其"先规划后实现"的固定流程是"变更后回退到哪一层"（全量重生成还是增量传播）的对照基线。

适用边界　面向一次性任务，无变更传播与多工件概念；不能据此认定已解决对齐问题。

### 14 智能体生成需求规格（LLMBA4RS）

A design science research approach to Large Language Model-Based Agents for Requirements Specification (LLMBA4RS) in low-code applications

P2　SCIE 期刊论文　Requirements Engineering

Rotar, C.; Zhang, Q. Requirements Engineering, 2025, 30: 399–422. DOI: 10.1007/s00766-025-00450-9

内容简述　结合检索增强生成与 CrewAI 多智能体，从少量功能需求辅助生成用户故事及相关需求，经三个低代码案例与从业者评价考察。

值得看及如何借鉴　智能体化规格生成的证据；其"检索上下文"设计可用于本课题变更传播时的上下文组装（旧 spec 条目 + 受影响代码 + 相关任务）。

适用边界　低代码场景；案例结果不能推广到复杂仓库的端到端变更对齐。

### 15 提示式需求分类

Are prompts all you need? Evaluating prompt-based Large Language Models (LLM)s for software requirements classification

P2　SCIE 期刊论文　Requirements Engineering

Binkhonain, M.; Alfayez, R. Requirements Engineering, 2025, 30: 423–443. DOI: 10.1007/s00766-025-00451-8

内容简述　比较多个模型及零样本、少样本、角色与思维链提示在需求分类上的表现，并与微调模型对照。

值得看及如何借鉴　变更类别分流（结构变更/参数变更/目标冲突）可借鉴其实验思路；规则路由、提示路由与训练分类器三种方案的比较框架可直接迁移为本课题传播分级器的设计实验。

适用边界　功能/安全标签不等于变更类型标签；新标签需要独立定义与多人标注。

### 16 Spec 模板如何选择

Benchmarking requirement template systems: comparing appropriateness, usability, and expressiveness

P2　SCIE 期刊论文　Requirements Engineering

Großer, K.; Ahmadian, A. S.; Rukavitsyna, M.; et al. Requirements Engineering, 2024, 29: 481–522. DOI: 10.1007/s00766-024-00427-0

内容简述　比较 EARS、Adv-EARS、Boilerplates、MASTeR、SPIDER 等需求模板的质量特征、读写效果与表达能力。

值得看及如何借鉴　条目化存储格式（本课题工件仓库的物理表示）选 EARS 类半形式化模板可降低传播判定与冲突检出的歧义；"最小 Spec 与完整 Spec"之分对应本课题 L0—L3 传播分级。

适用边界　模板改善表述不等于自动发现遗漏意图；结论受参与者经验影响。

### 17 非结构化文档提取需求（ReqNet）

ReqNet: an LLM-driven computational framework for automated requirements extraction from unstructured documents

P2　SCIE 期刊论文　Complex &amp; Intelligent Systems

Saleem, S.; Asim, M. N.; Dengel, A. Complex &amp; Intelligent Systems, 2026, 12: 38. DOI: 10.1007/s40747-025-02143-w

内容简述　比较语言模型表征与分类器的多种组合，从混杂文本中识别需求句，设置独立测试集并做组件消融。

值得看及如何借鉴　把既有代码注释、README 与旧文档转为条目化工件的预处理参考；其"识别—过滤—独立测试"的流程可搬用于变更条目抽取。

适用边界　需求识别与提取不等于对齐维护；标题中的 LLM 不是自主规划智能体。

### 18 LLM 测试综述与修复闭环

Software Testing With Large Language Models: Survey, Landscape, and Vision

P2　SCIE 期刊论文　IEEE Transactions on Software Engineering

Wang, J.; Huang, Y.; Chen, C.; et al. IEEE Transactions on Software Engineering, 2024, 50(4): 911–936. DOI: 10.1109/TSE.2024.3368208

内容简述　综述 LLM 在测试准备、测试生成、程序修复等任务中的使用，梳理提示方法、辅助技术、评价方式与主要挑战。

值得看及如何借鉴　传播完成后的复检器与独立验收模块的设计来源；重点区分覆盖率、测试通过率与真实需求满足程度——系统自生成测试可能与代码共享同一误解。

适用边界　自评不可作为最终验收；需要独立测试与人工抽样。

### 19 GitHub issue 中的对话信号

What characteristics make ChatGPT effective for software issue resolution? An empirical study of task, project, and conversational signals in GitHub issues

P2　SCIE 期刊论文　Empirical Software Engineering

Ehsani, R.; Pathak, S.; Parra, E.; et al. Empirical Software Engineering, 2026, 31: 22. DOI: 10.1007/s10664-025-10745-8

内容简述　分析 GitHub issue 中开发者与 ChatGPT 的共享对话，研究任务类型、项目特点、对话特征与帮助效果的关系，归纳无效回答的常见缺陷。

值得看及如何借鉴　对话消解器"何时问、问什么"的设计参考；其无效回答缺陷分类可转为消解对话质量检查表；"执行前可观察特征与事后指标"的区分提醒避免评估泄漏。

适用边界　观察性研究，相关性不能当因果；解决时长等事后信息不可喂给路由或消解决策。

### 20 软件工程智能体全景

Agents in software engineering: survey, landscape, and vision

P2　SCIE 期刊论文　Automated Software Engineering

Wang, Y.; Zhong, W.; Huang, Y.; et al. Automated Software Engineering, 2025, 32: 70. DOI: 10.1007/s10515-025-00544-2

内容简述　以感知、记忆、行动等模块组织大模型智能体与软件工程结合的研究版图，讨论任务应用、挑战与机会。

值得看及如何借鉴　本课题系统组件图（控制器、工件仓库、链接层、影响分析、传播器、检出器、消解器、复检器）的分类参照；跟踪直接竞争方法时按其分类继续检索。

适用边界　综述帮助定位，不是单一可复现基线；实验仍需选原始论文并固定实现。

### 21 分解式可执行表示

Code generation for legal metadata extraction: a decomposition-based in-context learning approach

P2　SCIE 期刊论文　Requirements Engineering

Singhal, A.; Breaux, T. Requirements Engineering, 2026, 31: 15. DOI: 10.1007/s00766-026-00468-7

内容简述　以人工设计的领域元模型为约束，通过分解式上下文学习把法律文本的结构与语义关系表示为可执行 Python 代码，并在留出文档上验证。

值得看及如何借鉴　用结构化 Spec 承载依赖与约束、以可执行表示做语义测试的做法，支持本课题"条目 + 关系"的仓库设计与传播后的一致性校验；分解方式可借鉴到变更条目的子操作划分。

适用边界　法律领域且依赖人工元模型与专家示例；不是通用软件项目的对齐方案。

### 22 工作量估计与传播成本

Large language models for agile effort estimation: a post-mortem study incorporating developer experience and optimism

P2　SCIE 期刊论文　Requirements Engineering

Villarrubia, C.; Villarrubia-Martin, E. A.; Vara, J. M.; et al. Requirements Engineering, 2026, 31: 9. DOI: 10.1007/s00766-026-00463-y

内容简述　让多个模型与开发者对用户故事做工作量分级，研究经验与乐观程度的影响，并将预测与事后实际工作量比较。

值得看及如何借鉴　传播分级 L0—L3 中"哪些变更值得全量重生成"需要成本估计，可借鉴其分级标签、真值设定与误差指标；提醒同时测量智能体实际耗时与 Token 成本。

适用边界　人类工作量只是复杂度代理变量；小规模事后样本不构成可靠预测器。

## P3 背景补充

### 23 需求工程的四个暗角

Four dark corners of requirements engineering

P3　SCIE 期刊论文　ACM Transactions on Software Engineering and Methodology

Zave, P.; Jackson, M. ACM Transactions on Software Engineering and Methodology, 1997, 6(1): 1–30. DOI: 10.1145/237432.237434

内容简述　从哲学与技术层面界定需求工程的基本问题：环境与机器的区分、共享现象、领域知识的作用，以及规格与环境契合（fit criteria）的验证。

值得看及如何借鉴　为"规格的语义"提供地基：冲突检出之所以可能，是因为规格承诺与领域假设可分离；对话消解中的"澄清"本质是向用户补全环境信息。写好绪论的问题定义可引用此文。

适用边界　形式化立场论文，无自动化机制与实证；需要自行桥接到 LLM 语境。

### 24 提示与领域知识的作用

Generative language models potential for requirement engineering applications: insights into current strengths and limitations

P3　SCIE 期刊论文　Complex &amp; Intelligent Systems

Saleem, S.; Asim, M. N.; Van Elst, L.; Dengel, A. Complex &amp; Intelligent Systems, 2025, 11: 278. DOI: 10.1007/s40747-024-01707-6

内容简述　考察 ChatGPT、Gemini 在需求提取、分类、问答与实体识别上的表现，分析不同领域知识提示的影响并与专用方法比较。

值得看及如何借鉴　双层检出的 LLM 层应拆成子操作（识别矛盾、发现缺口、判定越权）分别设计提示与评测，可参考其任务化拆分与领域知识注入方式。

适用边界　离线任务性能不等于端到端对齐效果；不要跨模型版本沿用绝对成绩。

### 25 真实团队怎样写规格

The state-of-practice in requirements specification: an extended interview study at 12 companies

P3　SCIE 期刊论文　Requirements Engineering

Franch, X.; Palomares, C.; Quer, C.; et al. Requirements Engineering, 2023, 28: 377–409. DOI: 10.1007/s00766-023-00399-7

内容简述　采访多家公司从业者，调查规格产物、模板、组织方式与工具，展示自然语言规格中歧义、不一致、不完整的真实痛点。

值得看及如何借鉴　开题与绪论的研究动机证据：规格痛点普遍存在且靠人工维护；构造实验任务时避免只测为模型精心编写的理想输入。

适用边界　特定地区与样本；不能推断所有团队现状，也不直接评价 AI 工具。

### 26 LLM 软件工程总览

Large Language Models for Software Engineering: A Systematic Literature Review

P3　SCIE 期刊论文　ACM Transactions on Software Engineering and Methodology

Hou, X.; Zhao, Y.; Liu, Y.; et al. ACM Transactions on Software Engineering and Methodology, 2024, 33(8): 1–79. DOI: 10.1145/3695988

内容简述　系统梳理 LLM 在软件工程中的任务、数据、优化与评价方法，覆盖需求、代码、测试等活动并讨论研究空白。

值得看及如何借鉴　搭建论文相关工作章节的结构骨架；沿其参考文献继续补齐最接近的方法。

适用边界　检索覆盖有时间边界，不能单独证明 2026 年创新性；需配合近期原始研究。

### 27 自动化需求工程基础

Advances in automated support for requirements engineering: a systematic literature review

P3　SCIE 期刊论文　Requirements Engineering

Umar, M. A.; Lano, K. Requirements Engineering, 2024, 29: 177–207. DOI: 10.1007/s00766-023-00411-0

内容简述　汇总自动化需求工程研究，按需求阶段、工具产物、自动化程度与评价方法梳理已有工作。

值得看及如何借鉴　"辅助、部分自动、自动"的分级可用来准确描述本课题自动化边界；为纯规则与传统 NLP 方法提供比较依据。

适用边界　检索覆盖至 2022 年，不能代表生成式智能体的最新进展。

### 28 自主智能体组件框架

A survey on large language model based autonomous agents

P3　SCIE 期刊论文　Frontiers of Computer Science

Wang, L.; Ma, C.; Feng, X.; et al. Frontiers of Computer Science, 2024, 18: 186345. DOI: 10.1007/s11704-024-40231-1

内容简述　从构建方式、能力获取、应用与评价等角度梳理大模型自主智能体，为规划、记忆、工具使用与行为执行提供统一视角。

值得看及如何借鉴　明确本课题贡献属"流程控制方法"而非新模型或新工具框架；评测维度可借鉴。

适用边界　应用面广，与编程非一一对应；应与第 20 篇配合阅读。

### 29 领域增强需求补全（ReqCompletion）

ReqCompletion: domain-enhanced automatic completion for software requirements

P3　SCIE 期刊论文　Requirements Engineering

Lian, X.; Ma, J.; Lv, H.; Zhang, L. Requirements Engineering, 2025, 30: 219–239. DOI: 10.1007/s00766-025-00441-w

内容简述　在 GPT-2 中结合知识注入与指针机制对需求前缀做下一词元推荐，并通过蒸馏研究补全速度与质量的取舍。

值得看及如何借鉴　区分"写得快"与"传播得对"的对照素材；可作为传播落笔时低成本辅助生成候选措辞的模块候选。

适用边界　交互式文本补全，不是变更规划、拆解或对齐系统。

### 30 零样本需求分类

Zero-shot learning for requirements classification: An exploratory study

P3　SCIE 期刊论文　Information and Software Technology

Alhoshan, W.; Ferrari, A.; Zhao, L. Information and Software Technology, 2023, 159: 107202. DOI: 10.1016/j.infsof.2023.107202

内容简述　探索无需任务专用标注的需求分类，利用上下文表征与 Transformer 方法区分功能、非功能与安全需求，分析标签文本与类别不平衡的影响。

值得看及如何借鉴　低数据条件下的零样本基线：变更类型与冲突类型标注初期数据少，可先建零样本基线再逐步替换为微调或提示路由。

适用边界　标签体系不等于变更类型体系，需独立定义；该期刊在小组导读中标注"收录状态待核验"，本清单按 Elsevier IST 为 SCIE 期刊处理，建议在 Web of Science 复核单篇记录。

## SCIE 核验说明

核验日期 2026 年 9 月 17 日。30 篇按期刊分布：Requirements Engineering 12 篇（06 07 08 10 14 15 16 21 22 24 27 29）、TOSEM 4 篇（04 13 23 26）、IEEE TSE 4 篇（01 02 03 18）、EMSE 2 篇（11 19）、Complex &amp; Intelligent Systems 2 篇（17 24）、JSS 1 篇（09）、Software &amp; Systems Modeling 1 篇（12）、Automated Software Engineering 1 篇（20）、Frontiers of Computer Science 1 篇（28）、STVR 1 篇（05）、IST 1 篇（30）。

核验依据：复用的 22 篇沿用小组导读的期刊收录核验（Springer 期刊官网直接列出 SCIE；TOSEM、TSE、JSS 经 DESY 机构期刊目录交叉核验）。新增 8 篇（01 02 03 04 05 11 12 23）的题录、DOI 与卷期页已通过 Crossref 于 2026-09-17 逐篇核验；其所属期刊（IEEE TSE、ACM TOSEM、Wiley STVR、Springer SoSyM、Springer EMSE）均为 SCIE 收录期刊。STVR 与 SoSyM 的收录状态可在 Clarivate Master Journal List 现场复核。第 30 篇（IST）沿用小组导读标注并建议复核。

以上核验不替代 Clarivate 当前记录与单篇入库证明。若课程或学院要求提交 SCIE 证明，请在学校 Web of Science Core Collection 中以 DOI 逐篇检索、限定 SCIE 并保存记录；期刊身份查询使用 Clarivate Master Journal List。全文访问：DOI 指向出版社页面，部分需学校订阅；在线发表年与卷期年不同的条目（03、05、11、12）已按卷期年标注。

## 附录 A　非 SCI 必读文献（课题直接相关，不计入 30 篇）

一，ProReFiCIA：Requirements-layer change impact analysis with LLM+RAG，arXiv 2511.00262，v6 2026-09。最近邻竞品，需求层影响分析（召回 85.7%，RAG 后 95.8%），止步需求层、无修复闭环——本课题差异化叙事的对照锚点。二，CASCADE：Spec-code 一致性检查，arXiv 2604.19400，FSE 2026。只检出不修复，是"检出后是否闭环"的对照。三，HiL-Bench：Human-in-the-loop 需求澄清基准，arXiv 2604.09408。提出 Ask-F1 与 blocker 分类（missing/ambiguity/contradiction），是消解器评测的指标来源。四，CLARITI：arXiv 2604.14624。相关性 × 可答性双准则的澄清问题工作，属 2025—2026 活跃澄清研究线，需在论文中显式区分（其对象是开发起点的不明确任务，本课题是变更与既有工件集的冲突）。五，GitHub Spec Kit 及其 Discussion #152（多工件变更传播议题）：工程动机证据与实验环境；配套预印本 arXiv 2604.05278（Spec Kit Agents）。

## 附录 B　与小组导读（D 编号）对照表

复用 22 篇：06=D04，07=D11，08=D10，09=D23，10=D03，13=D01，14=D02，15=D14，16=D16，17=D12，18=D17，19=D05，20=D18，21=D24，22=D15，24=D13，25=D30，26=D25，27=D26，28=D27，29=D28，30=D29。新增 8 篇（01 02 03 04 05 11 12 23）为按新方向定向检索，替换了原导读中的 8 篇会议论文（D06 MetaGPT、D07 规划验证、D08 分层规划、D09 SWE-bench、D19 SWE-agent、D20 ChatDev、D21 ReAct、D22 Reflexion）——会议论文与 SDD 预印本（Piskala 2602.00180、Vibe Coding 综述 2510.12399 等）如需引用仍可从附录 A 与先前调研文档取用。

## 可用于继续检索的英文检索式

一，"requirements traceability" AND ("change impact analysis" OR "co-evolution" OR "documentation" OR "inconsistency")。二，("specification" OR "requirements") AND ("change propagation" OR "multi-artifact" OR "consistency" OR "clarification") AND ("large language model" OR "LLM")。三，"spec-driven development" AND ("drift" OR "alignment" OR "code generation")。建议每季度执行一次并核对近邻竞品的新版本号。
