# 近期 AI 动态

## 确定搜索范围

采用用户给出的日期、时区、主题、来源类型和篇数。只说“近期”时，取含今天在内的 7 个日历日，截至查询时刻，开头写清起止日期和时区。给出多个主题时逐个检索，例如分别搜“智能体长期记忆”和“端侧推理”，每个主题使用领域常见的英文表述或别名。只给方向时可混合不同类型的材料。只问“最近有什么有趣的 AI 事件”时，从研究、工程实践和已发布的功能寻找候选。

## 找材料并打开原文

综合动态先查六个团队的一手来源，再补其他团队值得看的研究、独立博客或工具。六个团队之间按主题相关性、实质进展和开放状态排序。用户指定公司或主题时以其范围为准，某团队当周没有新进展就跳过。

| 优先团队 | 一手入口 |
|---|---|
| OpenAI | [新闻](https://openai.com/news/) |
| Anthropic | [新闻](https://www.anthropic.com/news) · [Claude 平台更新](https://platform.claude.com/docs/en/release-notes/overview) |
| Google / DeepMind | [Google AI](https://blog.google/innovation-and-ai/technology/ai/) · [DeepMind](https://deepmind.google/blog/) |
| DeepSeek | [官方更新日志](https://api-docs.deepseek.com/updates/) |
| 智谱 / Z.ai（GLM） | [模型更新日志](https://docs.z.ai/release-notes/new-released) · [研究发布](https://www.zhipuai.cn/en/research) |
| 阿里通义千问（Qwen） | [Qwen 博客](https://qwen.ai/blog) · [阿里云模型更新](https://help.aliyun.com/en/model-studio/newly-released-models) |

- **arXiv 论文。** 用原生 arXiv 检索标题和摘要，以 v1 首次提交时间筛选新论文。需要重大修订时另查版本历史，说明版本号和本次变化。下例中两个短语是同一主题的别名；独立主题分别运行，避免热门主题占满候选。短语召回过少时，换较短的关键词或在 arXiv 的[高级检索](https://arxiv.org/search/advanced)交叉核对。未指定主题可省略检索词，浏览 AI 相关分类。候选摘要用于筛选，写具体方法和数字前打开原文核对。
- **技术博客与报告。** 查作者个人站、实验室工程博客、项目主页、模型卡或正式发布的 PDF。用“主题词 + engineering / technical report / evaluation / postmortem”等检索，也找实现者的实测记录。报告可以与 arXiv 重叠；同一工作的论文、技术报告、博客放在一条中，链接分别指向技术细节和解读。
- **产品功能与公司进展。** 查产品更新日志、官方文档、项目 release、实验室公告。记录开放时间、适用对象以及正式可用、预览、候补或计划中的状态。公告日期和实际开放日期不同就分别写。公司声称取得突破时，给可核对的评测、基线、开放权重或复现实验，并说明证据来自发布方还是独立验证。

以下命令在仓库根目录运行。

```bash
S=.agents/skills/paper-reading/scripts
python "$S/recent.py" arxiv "web agent" "web agents" --days 7 --limit 15
python "$S/recent.py" feeds --days 7
```

两条命令都支持 `--through YYYY-MM-DD` 和 `--timezone Asia/Shanghai`。前面的 7 天示例用于动态简报里的论文候选。`feeds` 先列出六个团队官方订阅或更新日志中的候选，再列 Hugging Face Blog 和 GitHub Changelog。筛选时按实际发布团队归类，例如 Qwen 在 Hugging Face 发的官方文章也计入 Qwen。补查各团队官网与用户指定领域的其他一手材料，尤其是订阅没有覆盖的研究发布。出现 `errors` 时去对应官网补查。原文只给日期时保留该精度。

## 怎样交付

优先选择能具体回答“多了什么能力、解决了哪个瓶颈、读者能验证或用上什么”的材料。比如同一模型在同一基准上的受控对照、有可运行的公开实现、首次开放的产品功能，或能读到失败条件的工程复盘。对每个主题先保留直接相关的结果，再考虑多样性。同一事件按项目、版本、论文 ID 或 DOI 合并。用户只要博客、报告或论文时，按限定类型选；窗口内材料少时说明哪个主题或来源缺项。

综合简报默认约 15 条，材料丰富时可到 20 条。用户指定篇数时按其要求，核实后只有几条就给实际数量。按团队或主题分组，用连续编号方便后续说“读第 2 条”。每条用 **实际日期、类型、原标题或功能名** 起头，再用一两句话写清**发生了什么、为什么值得看**，末尾附一手链接。产品新闻注明开放状态，评测数据注明条件。跨午夜时可标“官方公告日期”。读者选中论文后走完整阅读流程，选中博客或公告则展开其证据。
