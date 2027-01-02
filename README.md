# Python 工程化实战：`py-todos`

一个从零逐步搭建的 Python 学习项目，完整走通「语法 → 分层架构与测试 → 网络容错 → Web API → 数据库并发 → 容器化 → 反向代理 → CI/CD 自动部署」这条现代 Python 工程链路。所有代码配有详细中文注释，适合作为学习参考或项目模板。

## 目录结构

```
py-stu/
├── 01_guess_number.py          # 示例1：基础语法（猜数字）
├── 02_expense_tracker.py       # 示例2：文件读写 + JSON（记账本）
├── 03_word_counter.py          # 示例3：字符串 + 正则 + Counter（词频统计）
├── 04_todo_cli.py              # 示例4：argparse 单文件版待办 CLI
│
├── todo_app/                   # 分层版待办（依赖注入 + 单元测试）
│   ├── models.py               #   Todo dataclass + 自定义异常
│   ├── storage.py              #   Storage 抽象接口 + JSON/内存实现
│   └── manager.py              #   业务逻辑层
│
├── weather_app/                # 调用 Open-Meteo 公开 API 的天气工具
│   ├── models.py               #   数据模型 + WMO 天气代码映射
│   ├── client.py               #   ABC 接口 + urllib 客户端
│   ├── resilience.py           #   带指数退避的 @retry 装饰器
│   └── service.py              #   城市解析 + 缓存 + 结果组装
│
├── db/                         # SQLAlchemy 2.0 + SQLite 持久层
│   ├── orm.py                  #   TodoRow 映射、Engine、WAL 配置
│   └── repository.py           #   SqliteTodoRepository 事务性 CRUD
│
├── web_api/                    # FastAPI Web 服务
│   ├── app.py                  #   路由（/todos、/weather、/health）
│   ├── db_router.py            #   /db/todos（每请求一个 Session）
│   ├── deps.py                 #   依赖注入容器
│   └── schemas.py              #   Pydantic 请求/响应模型
│
├── agent_app/                  # Agent 开发（LangChain + LangGraph，离线可跑）
│   ├── llm.py                  #   离线规则模型 + 真实 LLM 工厂
│   ├── tools.py                #   @tool 工具（安全计算器 + 天气查询）
│   ├── chain.py                #   第1课：LCEL 链（prompt | model | parser）
│   ├── agent.py                #   第2课：LangGraph ReAct 循环图
│   └── cli.py                  #   命令行入口
│
├── nginx/default.conf          # Nginx 反向代理配置
├── Dockerfile                  # 多阶段构建镜像
├── docker-compose.yml          # web + nginx 编排与数据卷
├── deploy.ps1                  # 本机一键部署脚本（含回滚）
├── .github/workflows/
│   ├── ci-cd.yml               # CI：测试 + 构建 + 推送 GHCR
│   └── deploy-local.yml        # CD：自托管 runner 部署到本机
├── tests/                      # 47 个单元测试（含多进程并发、API、Agent、离线测试）
└── requirements.txt            # 依赖清单
```

## 技术要点

| 主题 | 实现 |
|---|---|
| 面向对象 | `@dataclass`、`@classmethod` 工厂方法、`ABC` + `@abstractmethod` |
| 依赖注入 | 构造函数注入 → FastAPI `Depends` → `dependency_overrides` 测试替身 |
| 容错 | 带指数退避的重试装饰器、异常分层与 `from e` 异常链、超时控制 |
| 并发安全 | 对比 JSON 全量覆盖写与 SQLite 事务；主键自增、WAL 模式、`busy_timeout` |
| ORM | SQLAlchemy 2.0 声明式映射、`session_factory.begin()` 事务上下文 |
| Web API | FastAPI + Pydantic v2 校验、状态码语义、自动 OpenAPI 文档 |
| 容器化 | 多阶段构建、层缓存优化、非 root 用户、HEALTHCHECK |
| 反向代理 | Nginx `proxy_pass`、请求头转发、gzip、`depends_on` 健康等待 |
| CI/CD | GitHub Actions 测试门禁、GHCR 镜像发布、self-hosted runner 自动部署 |
| Agent | LangChain LCEL 链、LangGraph `StateGraph` ReAct 循环、`@tool`、离线假模型 |

## 环境要求

- Python 3.12+
- Docker 与 Docker Compose（容器部署时）
- Windows PowerShell 5.1 或 PowerShell 7（运行 `deploy.ps1`）

## 快速开始

### 1. 安装依赖

```powershell
python -m pip install -r requirements.txt
```

### 2. 运行单元测试

```powershell
python -m unittest discover -s tests -v
```

39 个测试全部离线可跑（网络、数据库、文件均用测试替身或临时目录隔离）。

### 3. 本地运行示例

```powershell
# 基础示例
python 01_guess_number.py
python -m todo_app.cli add "买菜"
python -m weather_app.cli 北京

# 数据库版 CLI
python -m db.cli

# 启动 Web API
uvicorn web_api.app:app --reload

# Agent 示例（离线可跑，无需 API Key）
python -m agent_app.agent
python -m agent_app.cli "帮我算 (8 + 2) * 3"
python -m agent_app.cli "你好" --chain
```

接真实模型：安装 `langchain-openai`，设置 `OPENAI_API_KEY`（或 `DEEPSEEK_API_KEY`），`get_chat_model()` 会自动切换，上层代码无需改动。

启动后访问 `http://127.0.0.1:8000/docs` 查看自动生成的 Swagger 文档。

## API 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| `GET` | `/health` | 后端健康检查 |
| `GET` | `/nginx-health` | Nginx 代理层健康检查 |
| `GET` / `POST` | `/todos` | JSON 文件版待办增删查 |
| `POST` | `/todos/{id}/done` | 标记完成 |
| `DELETE` | `/todos/{id}` | 删除待办 |
| `GET` / `POST` | `/db/todos` | 数据库版待办（每请求独立 Session） |
| `GET` | `/weather/{city}` | 查询城市实时天气（Open-Meteo，无需密钥） |

## Docker + Nginx 部署

整体架构：`浏览器 --80--> Nginx --内部网络 web:8000--> FastAPI`

```powershell
docker compose up -d --build      # 构建并后台启动
docker compose ps                 # 查看状态与健康检查
docker compose logs -f web        # 查看日志
docker compose down               # 停止并清理
```

- 唯一对外入口是 Nginx 的 80 端口，后端仅通过 `expose` 在内部网络可达
- 固定 Compose 项目名 `name: py-stu`、不写死 `container_name`，挂载锚定 `${DATA_HOST_DIR:-.}`，确保手动部署与 CI runner 部署操作同一组容器、同一份数据
- SQLite 数据库通过 `./docker-data:/app/data` 挂载到宿主机，容器重建不丢数据
- Nginx 访问日志在 `./nginx-logs/`

访问 `http://localhost/docs`、`http://localhost/db/todos`。

## 本机一键部署（含回滚）

```powershell
.\deploy.ps1              # 备份 -> 构建 -> 启动 -> 等 healthy -> 冒烟测试（失败自动回滚）
.\deploy.ps1 -Rollback    # 回滚到上一次成功部署的版本
```

## CI/CD

- **`ci-cd.yml`**：push / PR 到 `main` 时自动跑 39 个测试、校验 compose、构建镜像，通过后推送到 GitHub Container Registry（GHCR，使用内置 `GITHUB_TOKEN`，无需额外密钥）。
- **`deploy-local.yml`**：监听 `CI/CD` 成功后，在自托管的本机 runner 上执行 `.\deploy.ps1 -Image "ghcr.io/${{ github.repository }}:main"`，直接拉取 CI 推送的镜像部署（一次构建、到处部署），也可在 Actions 页面手动触发。使用 `shell: powershell` 兼容 Windows PowerShell 5.1。

要启用本机自动部署：
1. 在仓库 `Settings → Actions → Runners` 注册 self-hosted runner 并启动 `.\run.cmd`；
2. 把 GHCR 镜像包设为 Public（`Settings → Packages → 包名 → Change visibility`），使本机 `docker pull` 免登录。

敏感信息一律通过 GitHub Secrets 注入，不要硬编码。

## 安全说明

- `.gitignore` 已排除 `actions-runner/`（含 `.runner`、`.credentials` 等长期凭据）、`*.db`、数据文件、日志、`.env`、IDE 配置
- 若曾误提交过凭据，需立即吊销并重新生成，仅从索引移除不足以清除 Git 历史
- 天气 API 为公开免密钥服务；将来引入任何密钥请使用环境变量 / GitHub Secrets

## 学习路线回顾

1. **基础语法** → `01`~`04`
2. **分层与测试** → `todo_app/` + `tests/test_manager.py`
3. **网络与容错** → `weather_app/`（重试、日志、ABC、测试替身）
4. **Web API** → `web_api/`（FastAPI、Pydantic、依赖覆盖）
5. **数据库与并发** → `db/`（SQLAlchemy、事务、WAL、多进程并发验证）
6. **容器化与部署** → `Dockerfile` / `docker-compose.yml` / `nginx/` / `deploy.ps1`
7. **CI/CD** → `.github/workflows/`
