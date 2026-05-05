# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

SuperBizAgent 是基于 LangChain + FastAPI 的智能业务代理系统，支持 RAG 知识库问答和 AIOps 智能运维诊断。LLM 使用阿里云 DashScope（通义千问），向量数据库使用 Milvus，工具协议使用 MCP。

- **Python 版本**: >=3.11, <3.14
- **包管理**: uv（推荐）或 pip
- **安装依赖**: `uv pip install -e .` 或 `pip install -e .`
- **安装开发依赖**: `pip install -e ".[dev]"`

## 常用命令

### 启动服务

**Linux/macOS:**
```bash
make init      # 一键初始化：Docker Milvus → 启动 MCP + FastAPI → 上传文档
make start     # 启动所有后台服务（CLS MCP + Monitor MCP + FastAPI）
make stop      # 停止所有服务
make dev       # 前台开发模式启动 FastAPI（热重载，port 9900）
make restart   # 重启所有服务
```

**Windows（PowerShell/CMD）:**
```powershell
.\start-windows.bat   # 一键启动所有服务并上传文档
.\stop-windows.bat    # 停止所有服务
```

**手动启动（Windows 无 make 时）:**
```powershell
docker compose -f vector-database.yml up -d
python mcp_servers/cls_server.py       # port 8003
python mcp_servers/monitor_server.py   # port 8004
python -m uvicorn app.main:app --host 0.0.0.0 --port 9900
```

### 代码质量

```bash
make format         # ruff format + import 排序
make lint           # ruff check
make fix            # ruff check --fix + format
make type-check     # mypy app/
make test           # pytest（带覆盖率）
make test-quick     # pytest（无覆盖率，快速）
make check-all      # format + lint + test
make pre-commit     # 运行 pre-commit hooks
```

运行单个测试:
```bash
python -m pytest tests/test_example.py::test_func -v
```

### Docker 管理

```bash
make up        # 启动 Milvus Docker 容器
make down      # 停止 Milvus 容器
make status    # 查看 Milvus 容器状态
```

### 文档上传

```bash
make upload         # 上传 aiops-docs/ 下所有 Markdown 到向量库
make test-upload    # 测试上传单个文件
```

## 高层架构

### 服务依赖关系

运行本应用需要同时启动 4 个组件：

1. **Milvus**（Docker，port 19530）：向量数据库，存储文档 embedding。
2. **CLS MCP Server**（`mcp_servers/cls_server.py`，port 8003）：日志查询工具。
3. **Monitor MCP Server**（`mcp_servers/monitor_server.py`，port 8004）：监控数据工具。
4. **FastAPI**（`app/main.py`，port 9900）：主 API 服务，挂载静态前端 `static/`。

所有配置通过 `.env` 读取（`app/config.py` 使用 Pydantic Settings），**必须配置 `DASHSCOPE_API_KEY`**。

### RAG Agent（对话系统）

核心在 `app/services/rag_agent_service.py`：

- 使用 `langchain_qwq.ChatQwen` 原生集成 DashScope。
- Agent 通过 `langchain.agents.create_agent` 创建 ReAct 风格 Agent。
- 工具包含：知识库检索（`app/tools/knowledge_tool.py`）、获取时间（`app/tools/time_tool.py`）、以及动态加载的 MCP 工具。
- 会话持久化通过 `langgraph.checkpoint.memory.MemorySaver` 实现，`session_id` 直接映射为 `thread_id`。
- 消息修剪策略：保留首条 SystemMessage + 最近 6~7 条消息（`trim_messages_middleware`）。

### AIOps（智能运维诊断）

核心在 `app/services/aiops_service.py`，采用 **Plan-Execute-Replan** 模式：

- 基于 `langgraph.graph.StateGraph` 构建工作流。
- 三个节点：`planner`（制定计划）→ `executor`（执行步骤，调用 MCP 工具）→ `replanner`（评估并决定继续/结束）。
- `replanner` 通过条件边路由：若还有步骤则回到 `executor`，若已生成最终 `response` 则结束（`END`）。
- 通过 `astream(..., stream_mode="updates")` 实现 SSE 流式输出。

### MCP 客户端管理

`app/agent/mcp_client.py` 维护全局单例 `MultiServerMCPClient`：

- 配置来自 `.env` 中的 `MCP_CLS_*` 和 `MCP_MONITOR_*`，默认使用 `streamable-http` transport。
- 提供 `get_mcp_client_with_retry()`，内置指数退避重试拦截器（默认 3 次），失败时返回 `CallToolResult(isError=True)` 而非抛异常。
- RAG Agent 在首次查询时异步初始化 MCP 工具并合并到 Agent 工具列表。

### 向量存储分层

向量相关逻辑分散在多个服务中，由 `app/core/milvus_client.py` 统一管理 Milvus 连接：

- `vector_store_manager.py`: Collection 创建/删除/状态管理。
- `vector_embedding_service.py`: 调用 DashScope Embedding API（`text-embedding-v4`）。
- `vector_index_service.py`: 构建/更新向量索引。
- `vector_search_service.py`: 相似度检索。
- `document_splitter_service.py`: Markdown 文档分块（`CHUNK_MAX_SIZE=800`, `CHUNK_OVERLAP=100`）。

### LLM 工厂

`app/core/llm_factory.py` 使用 `ChatOpenAI` 通过 OpenAI 兼容模式调用 DashScope，`base_url` 默认为 `https://dashscope.aliyuncs.com/compatible-mode/v1`。这种方式便于后续切换其他兼容 OpenAI API 的模型提供商。

## 重要约定

- **代码风格**: ruff + black 双保险，行宽 100，Python 3.11+ 语法。
- **导入排序**: isort（profile=black），`app` 标记为 first-party。
- **日志**: 统一使用 `loguru`，日志文件按天轮转至 `logs/app_YYYY-MM-DD.log`。
- **类型检查**: mypy + pyright 并存，配置在 `pyproject.toml` 和 `pyrightconfig.json` 中，对 `dashscope.*`、`langchain.*`、`pymilvus.*` 忽略缺失 stub。
- **Windows 注意**: `make` 命令不可用，优先使用 `start-windows.bat` / `stop-windows.bat`；若手动启动，各服务需要独立终端窗口。
