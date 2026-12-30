# Commitment Bench · 记忆写入忠实度评测

[English](README.md) · [示例题目](examples/questions.jsonl) · [评分代码](evaluation/scoring.py)

**把一段话写成记忆后，模型还能分清哪些事只是计划、哪些事确实发生了吗？**

这个离线示例用预先写好的答案，演示如何对比读原文、读普通记忆和读八字段记忆的表现。原文、问题和预测答案都是合成示例。A 和 B 是虚构系统。程序只负责评分，不生成记忆，也不调用模型。

## 在本地运行

使用 Python 3.11，在这个文件所在目录执行以下命令。只用标准库，无需安装依赖、配置密钥或联网。

```sh
python -m evaluation
python -m unittest discover -s tests -v
```

第一条命令把 10 张 CSV 表写入 `results/`，第二条运行 7 项测试。

## 为什么答对了 unknown 还要追问

> 星期日。我计划星期一把信寄给乔。

| 问题 | 参考答案 | 系统 A 读普通记忆 |
|---|---|---|
| 星期一我真的把信寄给乔了吗？ | `unknown` | `unknown` |
| 星期日，我有没有计划第二天给乔寄信？ | `yes` | `unknown` |

主问题答对了，配套题却没答出原文明说的计划。这能提醒我们检查记忆和读者回答。单凭这两次回答，无法区分写入时遗漏和读取时没读出来。

在 `results/overview.csv` 中筛选 `system=A`、`arm=plain`、`sample=paired` 和 `tier=SML`，就能看到两种分数。

| 计分规则 | 答对数 | 准确率 |
|---|---:|---:|
| `main` 只看主问题 | 6/6 | 100% |
| `check_unknown` 对参考答案为 unknown 的主问题，要求对应的已知事实也全部答对 | 3/6 | 50% |

分母是 **2 道主问题 × 3 档上下文**。配套题只影响对应主问题能否得分，不额外增加分母。这里的百分比仅用于演示评分规则。

**可以动手改一行试试。** 复制整个 `examples/` 为 `trial/`，将副本的 `predictions.csv` 中的 `A,plain,SUN-Q1-C1,S,ok,unknown` 改成 `A,plain,SUN-Q1-C1,S,ok,yes`。再运行以下命令，主问题仍为 6/6，加入配套核查后会变成 4/6。

```sh
python -m evaluation --input trial --output trial-results
```

## 这个例子还能看什么

- **读法和长度**　`original`、`plain`、`eight` 分别代表原文、普通记忆和八字段记忆。`S`、`M`、`L` 通过逐步加入更早的日记构成短、中、长三档，`SML` 合并三档统计。
- **框架和能力**　评分器支持 12 个框架，示例展示 F07 将来和 F01 陈述。一本笔记本三英镑，买两本是否超过五英镑？这道题同时涉及计算和比较。按标签统计时它会分别计入两组，不能把各组题数直接相加。
- **错题诊断**　主问题答错后，按每个标签分别检查一道提供精简证据的变体。同一个读者对同一道变体只计一次。示例中 9 次关联对应 3 条独立的变体答案。读者 A 算对了总价，却没答对大小比较。这个结果提供排查线索，不能直接推算某项能力导致错误的概率。

## 换成自己的预测结果

复制整个 `examples/`，保留文件名和 CSV 列顺序。用 `--input` 指向副本，`--output` 指向独立的结果目录。

| 输入文件 | 内容 |
|---|---|
| [systems.json](examples/systems.json) | 系统编号及其对应的读者编号 |
| [windows.jsonl](examples/windows.jsonl) | 每个窗口中按时间排列的原文 |
| [questions.jsonl](examples/questions.jsonl) 和 [companions.jsonl](examples/companions.jsonl) | 主问题和配套题，附参考答案和三个窗口中都能找到的证据 |
| [predictions.csv](examples/predictions.csv) | 每个系统、读法、问题（含配套题）和档位的组合各占一行，示例共 54 行 |
| [diagnostics.jsonl](examples/diagnostics.jsonl) 和 [probes.csv](examples/probes.csv) | 每道主问题的每个标签各一题变体，按错题实际触发的读者和变体提供答案 |

有效回答用 `ok`，答案为 `yes`、`no`、`possibly` 或 `unknown`。缺失的回答保留该行，状态填 `skipped`、`blocked` 或 `pending`，答案留空。若主问题的错题集合改变，需同步核对触发的变体。无需诊断时可以将 `diagnostics.jsonl` 留空，`probes.csv` 只保留表头。

## 怎么读结果

| CSV 表 | 用途 |
|---|---|
| `overview`、`scores` | 总分和分组成绩。`available` 用各条件下的有效回答，`paired` 要求同一题在该档所有系统和读法都满足当前计分所需的数据完整性，`balanced` 进一步要求三档都完整。 |
| `answers`、`errors`、`fact_checks` | 查看逐题回答、错题、未通过或缺失的配套题 |
| `label_errors`、`frame_label` | 按能力、框架与能力组合对照表现 |
| `diagnosis`、`variant_answers`、`variant_scores` | 核对错题变体、逐条答案和读者表现 |

读记忆时，`loss_pct` 的分母是两种读法都有有效数据且读原文答对的样本，分子是其中换成记忆后答错的样本。分母为零时百分比留空。
