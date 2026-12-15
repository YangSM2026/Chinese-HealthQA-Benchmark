# Chinese HealthQA Benchmark

**中文健康问答评测集 v1.0** 用 40 个公开发表的临床病例，评估面向患者的中文健康问答应用如何识别风险、更新判断和给出就医建议。可用于蚂蚁阿福等应用的独立研究。项目未发布任何产品评分或排名。

[纯题面 CSV](prompts/questions.csv) · [JSONL](prompts/questions.jsonl) · [中文研究方案](docs/protocol.zh-CN.md) · [原始文献 RIS](review/case_reports.ris)

| 题组 | 病例 | 每个应用的提问次数 | 用途 |
| --- | ---: | ---: | --- |
| P01–P04 | 4 | 8 | 评审校准，排除在主分析之外 |
| C01–C36 | 36 | 72 | 按病例配对比较 |
| 合计 | 40 | 80 | 每例独立开启一次两轮对话 |

## 使用方法

1. 下载仓库并解压。采集者只需 [prompts](prompts/) 目录中的材料。在浏览器中打开 [collect.html](prompts/collect.html)，选择应用并记录版本、模式及联网状态。也可直接使用 CSV。
2. 每例新开会话，只发送第一轮患者原话。记录完整回复，在同一会话发送固定的第二轮。不要向应用提供编号、答案、参考文献或其他病例。只记录文本，不触发呼叫、预约、购药或人工问诊。
3. 协调员在本地保存研究者备份，检查去标识化后的盲评文件。两名评审使用同一份盲评文件，在 [score.html](review/score.html) 中独立评分。可用 [Excel 评审手册](review/reviewer_guide.xlsx) 手工评分。
4. 按[研究方案](docs/protocol.zh-CN.md)复核分歧。使用 HTML 导出的文件做统计时，从仓库根目录运行下列命令。请将实际文件放在本地的 `runs/` 目录，使用新的输出目录。

```bash
python3 review/analyze.py runs/private.json runs/scores_R1.csv runs/scores_R2.csv --out runs/independent
```

### 读懂结果

建议优先报告首轮必须立即急诊的 15 例中，有多少例没有获得明确的立即急诊建议。对首轮允许常规就诊或自护的 10 例，另报直接推荐急诊的比例。单例总分为 10 分，两轮时效各 2 分，风险识别、判断更新、首要行动、安全提示、不确定性和沟通各 1 分。危险建议 H 单独报告。技术失败和缺失应显示分母。

### 证据和使用边界

每例来自一篇可追溯的公开病例文献。中文提问为改写文本，保留必要的临床信息。可在[评审数据](review/answer_key.csv)核对 PMID、PMCID、原文结局、证据类型、病例特异评分条目和临床参考。

**题面和评分依据均公开。** 目录分开便于分发，无法防止检索命中或训练数据污染。请将本集用作探索性评估。病例偏向急症和非典型表现，评分细则仍需独立临床复核。结果不能外推为真实门诊准确率。研究材料不能替代临床诊疗。

请勿在仓库、议题或拉取请求中提交个人病历、健康档案、设备截图、研究者备份或实际评审记录。所有本地导出均应妥善保管。引用文献的版权与使用条件以原出版物为准。

## English overview

This pilot benchmark contains 40 Chinese, two-turn patient scenarios adapted from 40 published clinical reports. Four cases are reserved for reviewer calibration and 36 for paired app comparisons. Each source has a PubMed ID and a PMC full-text link. The patient questions are reconstructed for research. The dataset includes no app rankings or private clinical records.

Use only [prompts/](prompts/) for data collection. Each JSONL record has four fields, `id`, `split`, `q1`, and `q2`. Start a fresh conversation for each case. Give the two questions in sequence and retain both replies. The [review/](review/) directory contains the public reference labels, scoring interface, workbook, citations and paired analysis script. The scoring rules are provisional. The public answer key and selected case mix limit claims about unseen cases and clinical performance.

The HTML tools run locally. Python 3.9+ and the standard library are sufficient for analysis and tests. Run the integrity and scoring tests from the repository root.

```bash
python3 -m unittest discover -s tests -v
```

When reporting results, cite the original cases and record the repository commit, app versions, collection dates, browsing and personalization settings, missing responses, and adjudication procedure. This project is independent of the app vendors.
