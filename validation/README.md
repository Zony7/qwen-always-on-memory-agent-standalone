# Validation Assets

## 目录

- `aliyun_candidate_docs.csv`: 候选官方文档全集
- `first_batch_import_manifest.csv`: 第一批建议跑的 12 篇文档
- `raw_docs/`: 抓取并清洗后的本地测试文本
- `annotation_template.csv`: 标注模板
- `scoring_sheet.csv`: 打分模板

## 快速使用

先抓取官方文档：

```bash
cd /Users/zonyyueli/generative-ai/qwen-always-on-memory-agent
./.venv/bin/python scripts/fetch_validation_docs.py --limit 3
```

再批量导入：

```bash
./.venv/bin/python scripts/import_validation_batch.py --limit 3
```

如果后端不是默认地址：

```bash
./.venv/bin/python scripts/import_validation_batch.py --agent-url http://127.0.0.1:8890
```
