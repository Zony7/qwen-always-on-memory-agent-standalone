# Historical Fault Diagnosis Agent

一个用于本地 PoC 验证的历史故障诊断服务。

它做的事情很直接：

- 录入历史故障案例
- 将当前故障表示为通用 `incident_snapshot`
- 基于历史案例做匹配、排序和证据提示
- 输出候选根因、缺失证据和建议验证动作

这版仓库已经收敛为历史故障诊断方向，不再保留原先的常驻记忆产品形态。

## 当前能力

- FastAPI 后端
- Streamlit 单页诊断台
- SQLite 本地存储
- 内置样例案例导入
- 结构化诊断输出

## 安装

```bash
cd /Users/zonyyueli/qwen-always-on-memory-agent-standalone
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 启动后端

```bash
uvicorn memory_agent.api:app --host 127.0.0.1 --port 8890
```

也可以：

```bash
python -m memory_agent
```

## 启动前端

```bash
DIAGNOSIS_AGENT_URL=http://127.0.0.1:8890 streamlit run dashboard.py
```

## 主要接口

- `GET /health`
- `GET /status`
- `GET /cases`
- `POST /cases`
- `POST /cases/seed`
- `DELETE /cases`
- `POST /diagnose`
- `GET /runs`

## 示例

导入样例案例：

```bash
curl -X POST http://127.0.0.1:8890/cases/seed
```

执行诊断：

```bash
curl -X POST http://127.0.0.1:8890/diagnose \
  -H "Content-Type: application/json" \
  -d '{
    "question": "发布后服务 5xx 激增，SLB 健康检查失败，新版本实例异常",
    "incident_snapshot": {
      "title": "发布后服务异常",
      "products": ["ACK", "SLB"],
      "symptoms": ["5xx 激增", "健康检查失败", "新版本实例异常"],
      "recent_changes": ["Ingress 配置变更"],
      "evidence": ["异常集中于新版本实例"]
    },
    "top_k": 3
  }'
```

## 数据库

默认数据库路径：

```bash
./data/historical_diagnosis.db
```

可通过环境变量覆盖：

```bash
export DIAGNOSIS_DB_PATH=./data/custom.db
export DIAGNOSIS_HOST=127.0.0.1
export DIAGNOSIS_PORT=8890
```

## 文档

- 方案设计：[docs/historical_case_diagnosis_agent_design.md](/Users/zonyyueli/qwen-always-on-memory-agent-standalone/docs/historical_case_diagnosis_agent_design.md)
