# paper-reading

用 Codex 读论文、积累中文阅读笔记，也按自己的研究兴趣追踪近期 AI 动态。[阅读笔记索引](papers/README.md)

## 使用

在 Codex 客户端打开这个仓库，直接用中文提问，也可以在请求前加 `$paper-reading`。

### 读指定论文

> 读这篇 https://arxiv.org/abs/2612.04209

给标题、链接、arXiv ID、DOI 或本地 PDF 就能开始。**重点可选。** 默认先判断论文类型，交代数据来源、第一作者与第一单位、发表时间和录取状态，再讲背景、方法、证据与局限。引用次数标明来源和查询日期，有 arXiv ID 的论文分别列出 Google Scholar 和 alphaXiv 的查询结果。涉及训练时会主动解释训练数据、目标、更新的组件，以及推理时如何使用它们。想多看某一块时，可以再加一句“重点讲跨页表格”。

### 按研究方向找论文

| 想看什么 | 可以直接说 | 默认时间范围 |
|---|---|---|
| 近期新论文 | 找两篇智能体长期记忆的论文 | 近 6 个月，按首次公开日期，arXiv 用 v1 首次提交日期 |
| 近期顶会录取 | 找两篇智能体长期记忆方向最近被顶会主会录取的论文 | 近 12 个月，核对官方录取决定或接收名单及其日期 |

默认选两篇，逐篇读原文、比较差异。可以指定会议、时间段或届次，例如“只看最近两届 ICLR”。预印本首发时间和会议录取时间分别核实。

### 研究术语溯源

> Transformer

直接发一个术语就能开始。先解释英文原名、全称和含义，再追到源论文，按时间讲后续哪些工作改进了它、为什么影响大。想对照代码时，会给出按 star 排列的相关开源讲解、查询日期，以及值得先看的文件。也可以说“讲讲智能体里的 RSI，从最早的想法到现在”。缩写有多种解释时，会结合上下文确定领域。这个入口默认回溯完整历史。[术语溯源指南](.agents/skills/paper-reading/references/terms.md)

### 读 Hugging Face Daily

> 从今天的 Hugging Face Daily 里挑两篇文档解析论文，按平时的格式总结。

也可以说“读完 2026-11-30 的全部论文”，下次用“接着读 2026-11-30 剩下的”。单篇笔记收入笔记库，每天的清单与阅读进度保存在 `daily/YYYY-MM-DD/README.md`。

### 近期 AI 动态

> 这周 AI 圈有什么值得看？新模型、技术报告、博客和已经能试的新功能都算。

默认看含今天在内的最近 7 天，**优先 OpenAI、Anthropic、Google / DeepMind、DeepSeek、智谱 GLM 和阿里 Qwen**，再补其他团队的重要进展。通常约 15 条，内容多时可到 20 条，内容少就给实际数量。每条附日期、看点和一手链接。可以指定数量，或接着说“读第 2 条”。

## 一篇笔记长什么样

笔记开头列论文类型、数据来源、作者单位、发表和录取信息、引用次数。正文解释研究问题、方法和支撑结论的实验，并链接关键图表。每篇笔记保存在 `papers/`，按研究方向收入[阅读笔记索引](papers/README.md)。

## 维护

调整功能入口看 [SKILL.md](.agents/skills/paper-reading/SKILL.md)。调整笔记字段、引用口径或聊天摘要看[单篇笔记规范](.agents/skills/paper-reading/references/note.md)。分类分析和动态筛选分别见[分类型读法](.agents/skills/paper-reading/references/reading.md)与[近期动态指南](.agents/skills/paper-reading/references/recent.md)。

<details>
<summary>本地检索、Daily 索引与测试命令</summary>

在仓库根目录运行，使用 Python 3.9+ 标准库。

```bash
S=.agents/skills/paper-reading/scripts

# 按标题定位、找近期同方向论文、获取单篇原文
python "$S/source.py" search "Attention Is All You Need"
python "$S/recent.py" arxiv "long-term conversational memory" --months 6
python "$S/source.py" fetch https://arxiv.org/abs/1706.03762

# 查询时间窗内的 arXiv 论文或订阅源
python "$S/recent.py" arxiv "web agent" "web agents" --days 14
python "$S/recent.py" feeds --days 7

# 获取 Daily 快照，再从本地笔记重建当天索引
python "$S/daily.py" list 2026-11-30
python "$S/daily.py" index 2026-11-30

python -m unittest discover -s tests -v
```

`list` 默认复用已有快照。当天仍在收录时，用 `list YYYY-MM-DD --refresh` 刷新。原文保存在 `.paper-reading-cache/`，由 Git 忽略。

</details>
