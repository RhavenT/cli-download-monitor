# 下载量骤降，一定意味着需求下滑吗？

[在线交互看板](https://rhtang.com/portfolio/) · [SQL](monthly.sql) · [月度结果](monthly.csv) · [自动简报](brief.md) · [Power BI 工程](bi)

2026 年 6 月，Codex 在 npm 的下载总量环比下降 79.90%。如果按典型一天看，结论却反过来了。

| 指标 | 5 月 | 6 月 |
|---|---:|---:|
| 下载次数 | 239,381,470 | 48,111,986 |
| 日中位数 | 1,419,482 | 1,570,154.5 |
| 前六天贡献 | 83.73% | 20.30% |

5 月 7 日至月底的日均量为 155.78 万，6 月全月日均量约 160.37 万。截掉尖峰只是一项事后敏感性分析，不能用它估计真实用户增长。建议并列跟踪总量和中位数，先核对发布、缓存和自动构建日志，再判断是否需要调整产品策略。

## 复现

使用 Python 3.12 和 SQLite，在仓库根目录执行以下命令。

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python monitor.py
python -m unittest
```

默认读取 [npm 下载接口](https://api.npmjs.org/downloads/range/2026-01-01:2026-11-30/@openai%2Fcodex) 的四份原始响应。若需重新抓取相同区间，执行 `python monitor.py --fetch`，需要 curl，会更新快照。时间区间为 2026-01-01 至 11-30，按 API 返回日期，不跨包去重。四个包为 @openai/codex、@anthropic-ai/claude-code、@google/gemini-cli、opencode-ai。不同分发渠道的覆盖率不同。

1. 校验每个包的 334 个日期、包名和非负整数下载次数。缺失或重复日期会中断。
2. SQLite 用 ROW_NUMBER 计算中位数，LAG 算环比，DENSE_RANK 算四包内月排名。Pandas 独立核对总量、中位数与两项环比。
3. 每款工具用前四周相同星期几的中位数作基准。对加一平滑后的比值取对数，分别训练 Isolation Forest，输出 28 个待复核的工具日。预设比例 2%，固定随机种子。前 28 天无分数，标记为 False。模型在全期拟合，不能用于声称实时效果或检测准确率。基线会受先前尖峰影响。
4. [自动简报](brief.md) 列出指标方向背离和模型候选。两者独立计算，前六天集中度来自原始数据，并非模型命中率。

## Power BI

在支持 PBIP 与 PBIR 的 Windows Power BI Desktop 打开 bi/Monitor.pbip 并刷新。模型内置 1,336 行固定快照，无本地路径。两张趋势图、明细表和工具筛选器可联动。网页版和 PBIP 均为固定快照，重新运行脚本只更新 CSV 和简报。报表定义已做 JSON Schema 校验，未在 Desktop 实测。

唐若怀 · AI 辅助开发与分析
