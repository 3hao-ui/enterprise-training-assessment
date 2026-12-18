# 企业内部培训智能考核系统

> 基于 FastAPI + React/Ant Design 网页端 + Taro 小程序 + LangChain/LangGraph 的企业内训考核平台：上传培训资料 → 严格基于资料 RAG 出题（附原文溯源）→ 真·服务端防作弊判分 → AI 复盘报告 → 数据总览与成绩明细下钻，全链路闭环。
>
> 在线演示：http://47.120.34.207:8080 （管理端与员工端同一入口，按账号角色自动路由）
>
> 小程序端为本地演示：Taro 编译后用微信开发者工具打开 `frontend/dist`，测试号未发布。
>
> 网页端按桌面场景设计（多列表格 + 侧边导航 + 数据总览），**建议电脑打开**；手机场景由小程序端承担，这也是同一套后端拆成两个前端的原因。

---

## ✨ 核心功能

| 模块 | 说明 |
|---|---|
| 严格知识库 RAG + 原文溯源 | 考核模式禁用联网兜底工具，强制仅从企业培训资料向量召回，并在题目解析中附带原文依据 `source_quote`；自由练习保留 ReAct Agent 联网补充 |
| 结构化校验与自动纠错重试 | 出题解析层校验题量、单选/多选/判断答案与选项合法性，格式或规则不符时携带具体错误自动重试（最多 2 次）；交卷 AI 报告失败自动降级兜底，不丢成绩 |
| 异步任务 + 断点续答 | 网页端考核与小程序端均走异步任务创建 + 轮询；员工答题页支持 30 分钟实时倒计时与 `sessionStorage` 刷新断点恢复 |
| 真·服务端防作弊判分 | 开始考核下发脱敏题面（不含 `answer` / `explanation` / `source_quote`）；单题即时判分与最终交卷均在服务端完成，校验 `quiz_id` 归属、防重复提交与 30 分钟作答窗口 |
| 培训资料知识库 | PDF / Word / Markdown / TXT 上传 → `asyncio.to_thread` 非阻塞异步切片（1000/150）→ DashScope `text-embedding-v4` 入 ChromaDB，按用户隔离 |
| 账号与 RBAC + 接口防刷 | bcrypt（cost 12）+ JWT HS256 + 全端依赖回查数据库校验账号启用状态；高成本 LLM/登录接口内置滑动窗口限流；CORS 白名单可配置 |
| 管理端效率与报表下钻 | 数据总览仪表盘、员工批量导入（CSV/文本粘贴）、全量成绩 SQL 聚合、按考核筛选导出 CSV（UTF-8 BOM）、逐题作答明细与 AI 复盘抽屉下钻 |
| 双端共用一套后端 | 网页端（账号密码）与小程序端（微信静默登录）共用 `users` 表，靠 `role` 与接口分层区分 |

---

## 🏗 架构

```
浏览器 (React 19 + Vite + Ant Design 6)          微信小程序 (Taro 4 + React 18)
        │                                                │
        ▼                                                │
Nginx（宝塔站点，:8080）                                  │
   ├── /        → 前端静态产物 web/dist/                  │
   └── /api/    → 反向代理 127.0.0.1:8010 ────────────────┘
                    │
                    └─ FastAPI (uvicorn, 容器内 :8000)
                         ├─ aiomysql 连接池 → MySQL 8（9 张表，启动时幂等迁移）
                         ├─ 滑动窗口限流器 + 服务端判分 + 异步任务状态机
                         ├─ LangGraph ReAct Agent → DeepSeek（OpenAI 兼容协议）
                         │                         └→ 考核模式严格仅查 KB / 自由练习可选 Tavily
                         ├─ DashScope Embedding → ChromaDB（按用户分 collection）
                         └─ structlog 结构化日志
```

- 后端宿主机端口只绑 `127.0.0.1:8010`（`8000` 已被服务器上另一项目占用），公网只暴露 Nginx
- MySQL 容器不出内网，无宿主机端口映射
- 密钥全部走仓库根的 `.env`（已 gitignore），镜像构建时被 `.dockerignore` 排除

---

## 📦 目录结构

```
├── .github/workflows/ci.yml       CI：后端 pytest + 前端 lint/tsc/build
├── backend/
│   ├── app/
│   │   ├── main.py                FastAPI 入口 + 生命周期（启动即跑幂等迁移）
│   │   ├── core/
│   │   │   ├── config.py          pydantic-settings 读 .env
│   │   │   ├── db.py              aiomysql 裸连接池 + 9 张表幂等迁移
│   │   │   ├── auth.py            JWT 签发/解析 + 全端状态校验鉴权依赖
│   │   │   ├── rate_limit.py      内存滑动窗口限流器
│   │   │   ├── password.py        bcrypt 加盐哈希（cost 12）
│   │   │   └── security.py        内容安全关键词拦截
│   │   ├── llm/                   LangGraph Agent、出题/报告链（含校验重试）、Embedding
│   │   ├── prompts/               出题（含溯源）与复盘 Prompt
│   │   ├── services/              业务编排（考核、出题、判分、报告、知识库）
│   │   ├── repositories/          裸 SQL 数据访问层
│   │   └── api/v1/routes/         auth / admin / assessment / knowledge / quiz / report / user
│   ├── scripts/init_admin.py      管理员建号/重置口令（口令必须命令行传入，无默认值）
│   ├── tests/                     189 个用例（含防作弊、安全加固、校验重试集成测试）
│   └── Dockerfile
├── web/                           网页端（管理端 5 页 + 员工端 3 页 + 明细抽屉）
├── frontend/                      小程序端（Taro 4，编译 weapp / H5）
├── docs/                          需求分析 / 方案设计 / 部署手册 / 本地运行 / 项目总结
├── samples/                       演示用培训资料（虚构企业制度文档）
└── prototypes/                    早期 AI 生成的 HTML 原型
```

---

## 🚀 本地启动

```bash
# 1. 后端（需要本机 MySQL 8）
cd backend
cp .env.example .env              # 填 DeepSeek Key、MySQL 连接信息
pip install -r requirements.txt
python -m scripts.init_admin <管理员用户名> <密码>
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 2. 网页端
cd ../web && npm install && npm run dev

# 3. 小程序端（需微信开发者工具，导入目录选 frontend/dist）
cd ../frontend && npm install --legacy-peer-deps && npm run dev:weapp
```

完整环境差异说明见 [docs/本地运行环境记录.md](docs/本地运行环境记录.md) 与 [docs/保姆级本地运行指南.md](docs/保姆级本地运行指南.md)。

## 🧪 测试与检查

```bash
# 后端单元测试与集成测试
cd backend && python -m pytest -q
# 189 passed

# 前端类型检查、Lint 与生产构建
cd web && npx tsc --noEmit && npm run lint && npm run build
```

## 🖥 生产部署与版本升级

阿里云 ECS（Ubuntu 22.04）+ 宝塔面板：Docker Compose 起 `mysql + backend`，Nginx 在 8080 做静态托管与 `/api/` 反代。逐步命令、日常无损升级与回滚流程见 [docs/服务器部署操作手册.md](docs/服务器部署操作手册.md)。

---

## 🔧 几个值得说的设计取舍

**为什么开始考核不返回答案和解析。** 即使交卷在服务端判分，如果 `/start` 返回完整题目 JSON，考生打开浏览器 DevTools 即可直接看到标准答案。拆分成脱敏题面 `PublicQuestion` + 单题判分接口 `POST /assessments/{id}/answer` 后，题干下发与答案校验彻底物理隔离。

**为什么考核模式要禁用 RAG 的联网兜底工具。** 自由练习允许 Agent 查 Tavily 补充背景知识，但企业内训制度考核要求"制度怎么写就怎么考"，混入外部搜索结果会污染出题依据；同时要求输出 `source_quote` 原文短句，让每道题都可溯源。

**为什么不信任 JWT 里的 role 且统一回查数据库。** 管理员停用员工账号后，对方手里未过期的 Token 必须立即失效；`get_current_user` 与 `get_current_web_user` 统一校验账号状态，Token 里的 `role` 仅用于前端路由分流。

**为什么出题要做异步任务 + 轮询。** 一次 Agentic RAG 出题加结构校验重试可能需要 7~20 秒，长连接易被中间网关按 60s 超时切断；改为 `task_id` 轮询并校验任务归属人后，既避免超时又防止越权查看他人任务。

---

## ⚠️ 已知限制（诚实清单）

- 对外访问是 `http://IP:8080` 明文。未备案的 `.cn` 域名在任意端口都会被阿里云拦成 403；要上域名 + HTTPS 必须先完成 ICP 个人备案。
- 小程序用测试号，只能本地开发者工具演示；「关于小程序」面板里的名字由平台分配，改不了。
- 知识库向量库是本地文件（`./data/chroma`），限流器为单进程内存滑动窗口；单实例可用，多实例水平扩展需切换为 Qdrant/Milvus + Redis 限流。

---

## 📚 来源声明

本项目基于编程导航课程《Python 全栈 | AI 闯关学习小程序项目教程》（作者：程序员鱼皮，开源原型：[liyupi/yu-ai-learn](https://github.com/liyupi/yu-ai-learn)，MIT License）学习起步，在其基础上独立完成了产品重定位、网页端全套工程、RBAC 账号体系、企业考核领域模型、真服务端判分、严格 RAG 溯源与自动校验重试、全量报表与明细下钻以及生产部署与 CI 建设。上游 12 个提交（`d12efdf`…`d68cf0b`）完整保留在 `main` 分支历史中，`LICENSE` 未改动。
