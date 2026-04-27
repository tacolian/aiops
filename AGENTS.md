# SuperBizAgent —— AI 编码代理指南

> 本文件面向 AI 编码代理。如果你对人类用户文档感兴趣，请参阅 `README.md`。

---

## 项目概述

**SuperBizAgent**（`super-biz-agent-py`）是一个基于 Python 的企业级智能对话与运维助手系统，核心能力包括：

- **RAG 知识库问答**：基于 Milvus 向量数据库的检索增强生成，支持文档上传、自动分块与索引。
- **AIOps 智能诊断**：基于 LangGraph 的 Plan-Execute-Replan 模式，自动制定诊断计划、调用运维工具、动态调整步骤并生成结构化报告。
- **智能对话**：多轮对话 + 流式 SSE 输出，支持工具调用（知识检索、时间查询、MCP 工具）。
- **Web 界面**：纯静态前端（`static/`），提供对话和运维诊断交互界面。

项目主要使用**中文**编写注释和文档。

---

## 技术栈

| 层级 | 技术 |
|------|------|
| Web 框架 | FastAPI + Uvicorn |
| AI 编排 | LangChain + LangGraph |
| LLM | 阿里云 DashScope（通义千问），通过 `langchain-qwq` 的 `ChatQwen` 原生集成 |
| 向量数据库 | Milvus（通过 Docker Compose 部署）|
| 向量 Embedding | DashScope `text-embedding-v4`（1024 维）|
| 工具协议 | MCP（Model Context Protocol），使用 `fastmcp` + `langchain-mcp-adapters` |
| 配置管理 | Pydantic Settings（`pydantic-settings`），从 `.env` 文件加载 |
| 日志 | Loguru（按天轮转，保留 7 天，自动 zip 压缩）|
| 数据验证 | Pydantic v2 |
| 依赖管理 | `uv`（推荐）或 `pip` |

---

## 项目结构

```
super_biz_agent_py/
├── app/                          # 应用核心（主包）
│   ├── __init__.py               # 包初始化，自动加载日志配置
│   ├── main.py                   # FastAPI 应用入口，生命周期管理，路由注册
│   ├── config.py                 # Pydantic Settings 配置管理
│   ├── api/                      # API 路由层
│   │   ├── chat.py               # 对话接口（/api/chat, /api/chat_stream）
│   │   ├── aiops.py              # AIOps 诊断接口（/api/aiops，SSE 流式）
│   │   ├── file.py               # 文件上传与文档索引（/api/upload）
│   │   └── health.py             # 健康检查（/api/health）
│   ├── services/                 # 业务服务层
│   │   ├── rag_agent_service.py  # RAG Agent 服务（LangGraph + ChatQwen）
│   │   ├── aiops_service.py      # AIOps Plan-Execute-Replan 服务
│   │   ├── vector_store_manager.py      # 向量存储管理器
│   │   ├── vector_embedding_service.py  # Embedding 服务
│   │   ├── vector_index_service.py      # 向量索引服务
│   │   ├── vector_search_service.py     # 向量检索服务
│   │   └── document_splitter_service.py # 文档分块服务
│   ├── agent/                    # Agent 模块
│   │   ├── mcp_client.py         # MCP 客户端管理（全局单例，带重试拦截器）
│   │   └── aiops/                # AIOps 核心逻辑
│   │       ├── planner.py        # 计划制定器
│   │       ├── executor.py       # 步骤执行器
│   │       ├── replanner.py      # 重规划器
│   │       ├── state.py          # PlanExecuteState 状态定义
│   │       └── utils.py          # 工具函数
│   ├── models/                   # Pydantic 数据模型
│   │   ├── request.py            # 请求模型（ChatRequest, ClearRequest）
│   │   ├── response.py           # 响应模型
│   │   ├── aiops.py              # AIOps 请求模型
│   │   └── document.py           # 文档模型
│   ├── tools/                    # LangChain 工具集
│   │   ├── knowledge_tool.py     # 知识库检索工具（retrieve_knowledge）
│   │   └── time_tool.py          # 时间工具（get_current_time）
│   ├── core/                     # 核心组件
│   │   ├── llm_factory.py        # LLM 工厂（OpenAI 兼容模式调用 DashScope）
│   │   └── milvus_client.py      # Milvus 客户端管理器（全局单例）
│   └── utils/
│       └── logger.py             # Loguru 日志配置
├── mcp_servers/                  # MCP 服务器（独立进程）
│   ├── cls_server.py             # CLS 日志查询服务（端口 8003）
│   ├── monitor_server.py         # 监控数据服务（端口 8004）
│   └── README.md
├── static/                       # Web 前端（纯静态）
│   ├── index.html
│   ├── app.js
│   └── styles.css
├── aiops-docs/                   # 运维知识库 Markdown 文档（用于上传向量库）
├── logs/                         # 日志目录（Loguru 自动创建）
├── uploads/                      # 上传文件临时目录
├── volumes/                      # Milvus 数据持久化目录（Docker 卷映射）
├── .env                          # 环境变量配置（需手动创建，包含 API Key）
├── pyproject.toml                # 项目配置、依赖、工具配置
├── uv.lock                       # uv 依赖锁定文件
├── Makefile                      # Linux/macOS 项目管理命令
├── start-windows.bat             # Windows 一键启动脚本
├── stop-windows.bat              # Windows 一键停止脚本
├── vector-database.yml           # Milvus Docker Compose 配置
└── pyrightconfig.json            # Pyright 类型检查配置
```

---

## 运行时架构

系统由 **4 个独立进程**组成：

1. **FastAPI 主服务**（`app.main:app`）
   - 端口：`9900`
   - 职责：HTTP API、Web 界面、RAG 对话、AIOps 诊断流式输出
   - 启动时自动连接 Milvus，关闭时释放连接

2. **CLS MCP 服务**（`mcp_servers/cls_server.py`）
   - 端口：`8003`
   - 传输：`streamable-http`
   - 职责：日志主题查询、日志搜索（Mock 数据）

3. **Monitor MCP 服务**（`mcp_servers/monitor_server.py`）
   - 端口：`8004`
   - 传输：`streamable-http`
   - 职责：CPU/内存监控指标查询（Mock 数据，动态生成时间序列）

4. **Milvus 向量数据库**（Docker Compose）
   - 端口：`19530`（gRPC/HTTP）
   - 包含：etcd、minio、standalone、attu（Web UI: `localhost:8000`）
   - 数据持久化：`volumes/` 目录

### 启动顺序

```
Docker Compose 启动 Milvus → 启动 CLS MCP → 启动 Monitor MCP → 启动 FastAPI → 上传文档
```

---

## 配置说明

所有配置通过 `.env` 文件管理（`app/config.py` 使用 `pydantic-settings` 加载）。

**关键环境变量**：

```bash
# 必填：阿里云 DashScope
DASHSCOPE_API_KEY=your-api-key
DASHSCOPE_API_BASE=https://dashscope.aliyuncs.com/compatible-mode/v1
DASHSCOPE_MODEL=qwen-max

# Milvus 配置
MILVUS_HOST=localhost
MILVUS_PORT=19530

# RAG 配置
RAG_TOP_K=3
CHUNK_MAX_SIZE=800
CHUNK_OVERLAP=100

# MCP 服务配置
MCP_CLS_URL=http://localhost:8003/mcp
MCP_MONITOR_URL=http://localhost:8004/mcp
```

> **注意**：`.env` 文件包含敏感信息，**不可提交到 Git**。项目已配置 `.gitignore`。

---

## 构建与运行命令

### 环境要求

- Python `>=3.11, <3.14`
- Docker & Docker Compose（用于 Milvus）
- 阿里云 DashScope API Key

### 安装依赖

```bash
# 使用 uv（推荐）
pip install uv
uv venv
source .venv/bin/activate  # Linux/macOS
# .venv\Scripts\activate   # Windows
uv pip install -e ".[dev]"

# 或使用 pip
pip install -e ".[dev]"
```

### 启动服务

**Linux/macOS**：

```bash
make init      # 一键初始化：Docker → 服务 → 上传文档
make start     # 启动所有服务（MCP + FastAPI）
make stop      # 停止所有服务
make restart   # 重启所有服务
make dev       # 开发模式（前台，热重载）
```

**Windows**：

```powershell
# 注意：start-windows.bat 目前存在路径问题，建议手动执行
# 1. 启动 Milvus
docker compose -f vector-database.yml up -d
# 2. 启动 MCP 服务（两个独立窗口）
python mcp_servers/cls_server.py
python mcp_servers/monitor_server.py
# 3. 启动 FastAPI
python -m uvicorn app.main:app --host 0.0.0.0 --port 9900
```

### 常用开发命令

```bash
make format          # 格式化代码（ruff + black）
make lint            # 代码检查（ruff）
make fix             # 自动修复代码问题
make type-check      # 类型检查（mypy）
make security        # 安全检查（bandit）
make test            # 运行测试（pytest + coverage）
make test-quick      # 快速测试（无 coverage）
make check-all       # 运行所有检查（format + lint + test）
make coverage        # 生成并打开覆盖率报告
make clean           # 清理临时文件
```

---

## 代码风格指南

### 格式化与检查

- **行长度**：`100`
- **格式化器**：Black（`tool.black`）+ Ruff format（`tool.ruff`）
- **Import 排序**：isort（profile = black）
- **代码检查**：Ruff（替代 flake8），规则包括 `E, W, F, I, C, B, UP`
- **类型检查**：mypy（配置较宽松，`disallow_untyped_defs = false`）
- **安全检查**：bandit（跳过 `B101, B601`）

### 编码约定

- **语言**：注释、文档字符串、日志、变量名均使用**中文**。
- **文档字符串**：使用 `"""三引号"""`，首行简要说明，后续详细描述。
- **类型提示**：鼓励使用但非强制。函数参数和返回值建议标注类型。
- **字符串引号**：代码中使用双引号 `"`，f-string 广泛使用。
- **单例模式**：服务类（`RagAgentService`、`AIOpsService`、`MilvusClientManager` 等）使用模块级全局实例。
- **日志**：统一使用 `loguru.logger`，禁止直接使用 `print`。
- **异常处理**：服务层捕获异常并记录日志，API 层返回统一错误响应。

### Import 规范

```python
# 标准库
import sys
from typing import Dict, Any

# 第三方库
from fastapi import FastAPI
from loguru import logger
from langchain_core.messages import HumanMessage

# 项目内部
from app.config import config
from app.core.milvus_client import milvus_manager
```

---

## 测试说明

### 测试框架

- **pytest** + **pytest-asyncio**（`asyncio_mode = auto`）
- **pytest-cov**（覆盖率报告）
- **pytest-mock**

### 测试配置（`pyproject.toml`）

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
python_files = ["test_*.py", "*_test.py"]
asyncio_mode = "auto"
addopts = [
    "--cov=app",
    "--cov-report=term-missing",
    "--cov-report=html",
]
```

### 重要提醒

> **当前项目中没有 `tests/` 目录。** 如果你需要添加测试，请在项目根目录创建 `tests/` 文件夹，并遵循 pytest 的命名约定（`test_*.py`）。

---

## 安全注意事项

1. **API Key 保护**
   - `DASHSCOPE_API_KEY` 必须存放在 `.env` 文件中，**严禁硬编码到源码**。
   - `.env` 已加入 `.gitignore`，不会被提交。

2. **CORS 配置**
   - `app/main.py` 中 `allow_origins=["*"]` 是开发配置，**生产环境必须限制为具体域名**。

3. **MCP 服务**
   - MCP 服务器当前运行在 `127.0.0.1`，仅本地访问。如需暴露到网络，需增加认证机制。
   - `mcp_servers/` 中的工具目前返回 **Mock 数据**，生产环境接入真实 CLS/监控系统时需校验输入参数。

4. **文件上传**
   - `app/api/file.py` 处理文件上传并存储到 `uploads/` 目录，注意限制文件大小和类型，防止路径遍历。

5. **Bandit 配置**
   - 跳过了 `B101`（assert 使用）和 `B601`（shell 调用），在编写新代码时仍需注意避免在 assert 中执行有副作用的操作。

---

## 关键设计模式

### 1. RAG Agent 服务（`app/services/rag_agent_service.py`）

- 使用 `langchain_qwq.ChatQwen` 原生集成 DashScope。
- 基于 `langchain.agents.create_agent` 创建 ReAct Agent。
- 工具包括：本地工具（`retrieve_knowledge`、`get_current_time`）+ MCP 工具（延迟初始化）。
- 使用 `MemorySaver` 作为 checkpointer 实现会话持久化。
- 支持流式（`astream`）和非流式（`ainvoke`）两种模式。

### 2. AIOps Plan-Execute-Replan（`app/services/aiops_service.py`）

- **Planner**：根据用户输入和知识库经验文档，生成结构化执行计划（`List[str]`）。
- **Executor**：依次执行计划步骤，调用 MCP 工具获取数据。
- **Replanner**：评估执行结果，决定继续执行、调整计划或生成最终报告。
- 状态使用 `PlanExecuteState`（`TypedDict`），`past_steps` 使用 `operator.add` 实现追加更新。

### 3. MCP 客户端（`app/agent/mcp_client.py`）

- 全局单例 `_mcp_client`，避免重复初始化。
- 提供 `get_mcp_client_with_retry()`，内置指数退避重试拦截器（最多 3 次）。
- 支持 `force_new` 参数创建非缓存实例。

### 4. Milvus 客户端（`app/core/milvus_client.py`）

- 全局单例 `milvus_manager`。
- 自动处理 collection 创建、索引构建、维度校验（自动删除并重建维度不匹配的 collection）。
- 包含针对 `langchain_milvus` 兼容性问题的 monkey-patch（`_patch_pymilvus_milvus_client_orm_alias`）。

---

## 常见陷阱

1. **Windows 启动脚本路径错误**：`start-windows.bat` 最后一行执行的是 `python -m src.main`，但实际入口是 `app.main`。手动启动时应使用 `python -m uvicorn app.main:app --host 0.0.0.0 --port 9900`。

2. **Python 版本**：`pyproject.toml` 要求 `>=3.11`，但 `.pre-commit-config.yaml` 和 `pyrightconfig.json` 仍引用 `python3.10` / `3.10`，可能需要同步更新。

3. **Milvus 连接问题**：如果 `langchain_milvus` 抛出 `ConnectionNotExistException`，通常是因为 monkey-patch 未生效。确保 `milvus_client.py` 在导入 `langchain_milvus` 之前被加载。

4. **MCP 工具延迟加载**：`RagAgentService` 和 `planner.py` 中的 MCP 工具是**异步延迟初始化**的，第一次对话请求时会触发工具加载，可能略有延迟。

5. **向量维度**：当前统一使用 `1024` 维（`text-embedding-v4`）。如果更换 embedding 模型，必须同步修改 `MilvusClientManager.VECTOR_DIM` 并重建 collection。

---

## 扩展指南

### 添加新的 MCP 工具服务器

1. 在 `mcp_servers/` 下创建新的 `*_server.py`，使用 `fastmcp.FastMCP` 定义工具。
2. 在 `app/config.py` 的 `Settings` 中添加该服务器的 URL 配置项。
3. 在 `mcp_servers` property 中注册新服务器。
4. 更新 `Makefile` 和批处理脚本以启动/停止新服务。

### 添加新的 API 接口

1. 在 `app/api/` 下创建新的路由模块或使用现有模块。
2. 在 `app/models/` 中定义请求/响应 Pydantic 模型。
3. 在 `app/main.py` 中使用 `app.include_router()` 注册路由。

### 添加新的本地工具

1. 在 `app/tools/` 下使用 `@tool` 装饰器定义函数。
2. 在 `app/tools/__init__.py` 中导出。
3. 在 `RagAgentService` 或 `planner.py` 的工具列表中引用。

---

## 相关文件速查

| 需求 | 文件 |
|------|------|
| 查看/修改 API 路由 | `app/api/*.py` |
| 查看/修改业务逻辑 | `app/services/*.py` |
| 查看/修改数据模型 | `app/models/*.py` |
| 查看/修改配置项 | `app/config.py` + `.env` |
| 查看/修改日志配置 | `app/utils/logger.py` |
| 查看/修改 LLM 调用方式 | `app/core/llm_factory.py` |
| 查看/修改向量数据库逻辑 | `app/core/milvus_client.py` |
| 查看/修改 AIOps 诊断流程 | `app/agent/aiops/*.py` + `app/services/aiops_service.py` |
| 查看/修改 MCP 客户端 | `app/agent/mcp_client.py` |
| 查看/修改 MCP 服务器 | `mcp_servers/cls_server.py`, `mcp_servers/monitor_server.py` |
| 查看/修改前端 | `static/index.html`, `static/app.js`, `static/styles.css` |
| 查看/修改项目依赖 | `pyproject.toml` |
| 查看/修改代码质量配置 | `pyproject.toml` + `.pre-commit-config.yaml` |
