# 按主要贡献选择读法

先问“其他研究者为什么会引用这篇论文”。若同时发布模型和数据集，以作者要建立的主要主张决定主类型；另一项贡献确实需要单独解释时再补充。章节标题随论文而定。

| 类型 | 如何读 | 写进笔记的证据 |
|---|---|---|
| 方法或模型 | 在已有方法失败的具体场景中解释新设计。沿一个输入走到中间状态和输出，讲清关键公式或决策相对基线改变了什么。 | 支撑每项改进的主实验或消融，是否控制数据、训练预算和推理开销。 |
| Benchmark 或数据集 | 从一道原题或一个真实任务讲起。解释样本来源、筛选、标注、质检和评分，以及分数怎样代表作者想测的能力。 | 人类或随机基线、评委一致性、数据污染、难度饱和；说明哪些因素也能影响分数。 |
| 实证或分析 | 指出观察对象、被操纵的变量和保持不变的条件，列出至少一个与数据相容的其他解释，并检查作者做过哪些区分性实验。 | 对照条件、误差或运行次数；换模型、种子、提示词、样本后是否复现。 |
| 系统或工程 | 用一次请求或任务走通数据流，定位实际瓶颈，解释系统在延迟、吞吐、质量、资源间的取舍。 | 硬件、负载、并发、基线配置和尾延迟等与主张相关的测量条件。 |
| 理论 | 先用通俗语言复述定理，再给对象、假设和结论。解释证明中不可替代的一步，以及和已有界的距离。 | 对应定理或引理编号、成立条件、紧致性、反例或假设放松后的变化。 |
| 综述或观点 | 综述检查检索范围、纳排条件和分类轴，用相邻两类解释分类意义；观点文重建立场、论据、最强异议和作者回应。 | 关键原始研究、支持和冲突证据；点明哪些结论来自综合、哪些仍是作者的主张。 |

讲研究动机时可问“只知道当时的失败现象，怎么会想到这一步”。只有作者写明的内容可归为作者本人的动机。写实验时先提出它要回答的问题，再交代实验设计、结果和解释。论文漏报控制条件时记录“未报告”，并说明它影响哪项判断。

DeerFlow 的论文评阅模板把主张与文中证据逐项对应。ChatPaper 的摘要提示先追问已有方法遇到什么问题，再看新方案和验证任务。paper-analyzer 沿一个输入讲清中间步骤和输出，适合解释方法。短摘要可沿用这些问题，把篇幅留给决定结论的步骤和对照。[DeerFlow 评阅模板](https://github.com/bytedance/deer-flow/blob/8bb14fa1a7bf7e6ee0631db4db9168962edbc31f/skills/public/academic-paper-review/SKILL.md#L55-L81) · [ChatPaper 摘要提示](https://github.com/kaixindelele/ChatPaper/blob/e09289b648a5178e244340d6a87462b93cefe939/chat_paper.py#L696-L704) · [paper-analyzer 方法说明](https://github.com/zsyggg/paper-craft-skills/blob/1b7edd280927187070a99e5437b3e0a4221ccc00/skills/paper-analyzer/SKILL.md#L49-L57)

这些读法借鉴了 [PaperForge 的问题清单](https://github.com/FeijiangHan/PaperForge/blob/main/.agents/skills/paper-reading-zh/SKILL.md)、[DeepPaperNote 的分类问题](https://github.com/917Dhj/DeepPaperNote/blob/main/skills/deeppapernote/scripts/type_profiles.py) 和 [paper-analyzer 的实现对照](https://github.com/zsyggg/paper-craft-skills/blob/main/skills/paper-analyzer/SKILL.md)。
