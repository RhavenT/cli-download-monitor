# AI 编程工具下载趋势与异常监测

![Tests](https://github.com/RhavenT/cli-download-monitor/actions/workflows/test.yml/badge.svg)

SQLite · Pandas · 抗污染 MAD 稳健检测 · Power BI
[在线看板](https://rhtang.com/portfolio/analysis/) · [月度 SQL](monthly.sql) · [分段 SQL](compare.sql) · [等周期 SQL](weeks.sql) · [滚动回测](backtest.py) · [异常简报](brief.md) · [Power BI 工程](bi)

---

![Codex 日下载量与末 21 天、末 14 天日均环比](assets/cli_overview.png)

## 项目概述

基于 2026 年 1–11 月四款主流 AI 编程工具（Codex、Claude Code、Gemini CLI、OpenCode）的 1,336 条 npm 日下载记录，识别月度总量与日常水平的口径背离，评估版本发布对照，并比较四种异常检测规则的报警日期。

```mermaid
flowchart LR
  A["npm Downloads API<br/>4 款 CLI 1,336 条日记录"] --> B["monitor.py<br/>抗污染 MAD 基线检测"]
  B --> C["SQLite 内存库<br/>monthly / compare / weeks SQL"]
  C --> D["backtest.py<br/>1,000 样本外工具日回测"]
  D --> E["brief.md + CSV 快照<br/>在线看板 / Power BI"]
```

| 指标（Codex） | 2026 年 5 月 | 2026 年 6 月 | 环比变化 |
|---|---:|---:|---:|
| 月下载总量 | 239,381,470 | 48,111,986 | −79.90% |
| 日下载中位数 | 1,419,482 | 1,570,154.5 | +10.61% |
| 前六天占比 | 83.73% | 20.30% | — |

## 核心成果

- **峰值集中度**：5 月与 6 月总量差额为 191,269,484 次，其中前六天差额占 **99.69%**。
- **窗口敏感性**　分别取两月末 21 天与末 14 天，6 月日均下载量环比分别为 **−3.86%** 和 **+5.72%**。若在 21 天窗口内仅移除 5 月 11 日，按剩余天数计算日均，变化为 **+17.27%**。更改观察窗口与单独删除一天的结果不同。
- **版本对照**　Codex 0.128.0 发布当日（4 月 30 日）起七天累计 2.14 亿次下载，是前七天的 35.84 倍。98 个可比较稳定版发布日的倍数中位数为 1.12。窗口重叠，峰值成因仍需结合构建日志核实。
- **异常候选**　MAD 规则按日更新，以此前四周同一星期几的中位数为基准。已标记的历史值以基准替换，阈值用最近 56 个未标记对数残差计算，修正 Z 分数阈值为 3.5。其余三法按周更新，每次使用前 56 天残差。全期筛出 23 个 MAD 候选，其中 20 个处于四方法共同回测区间。两类规则的基线和更新时间均不同。

| 规则（1,000 个样本外工具日） | 四款合计 | Codex | 4/30–5/6 标记天数 | 5/11 | 随后三个周一标记天数 |
|---|---:|---:|---:|---|---:|
| 均值 ± 3σ | 20 | 7 | 7 / 7 | 未标记 | 0 |
| 1.5 倍四分位距 | 48 | 12 | 7 / 7 | 标记 | 3 |
| 孤立森林 | 54 | 10 | 7 / 7 | 未标记 | 1 |
| MAD | 20 | 8 | 7 / 7 | 标记 | 0 |

三个周一为 5 月 18 日、5 月 25 日和 6 月 1 日。没有独立标注，无法估算总体准确率和误报率。

## 口径与局限

- 下载次数包含 CI 自动构建与重复安装，不直接等价于活跃用户数或留存变化。
- 版本发布窗口存在时间重叠，描述性倍数对照不足以作因果归因，需结合构建日志与发版公告复核。

## 复现

```sh
python -m pip install -r requirements.txt
python monitor.py
python backtest.py
python sync_bi.py
python sync_bi.py --check
python -m unittest -v
```

Power BI 内嵌 1,336 行固定快照。自动测试逐日核对下载量和异常标记。更新 CSV 后须运行同步脚本。

默认读取 [raw](raw) 中四份 npm Downloads API 快照（`2026-01-01` 至 `2026-11-30`）；执行 `python monitor.py --fetch` 可重新拉取。`bi/Monitor.pbip` 已通过 PBIR JSON Schema 校验，未在 Windows Power BI Desktop 实机验证。

唐若怀 · 个人项目 · MIT License
