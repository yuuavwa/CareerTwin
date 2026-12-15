# CareerTwin

**Beyond the Resume. / 不止于简历，更完整地认识我。**

面向单用户、少量 HR / 面试官访问的个人职业数字分身 MVP：uni-app + Vue 3 + TypeScript、FastAPI + Pydantic、SQLite WAL + FTS5、DeepSeek OpenAI-compatible Chat Completions。无需 Redis、向量数据库或独立 Agent 服务。

功能包括：职业主页、动态简历、GitHub 技术作品集、专利与证书、技术知识图谱、JD 智能匹配、带证据引用的 AI 职业助手，以及私人管理后台（资料导入、草稿审核发布、版本回退）。默认提供明确标注的虚构演示数据与 mock AI Provider，未配置 API Key 时也可完整跑通流程。

## 技术栈与目录

- `frontend/`：uni-app + Vue 3 + TypeScript，H5 与微信小程序共用业务代码，H5 为优先验证端。
- `backend/`：FastAPI + Pydantic + SQLite，包含数据模型、检索、图谱、JD 匹配、受限 Agent 工具循环与 CLI。
- `deploy/`：Nginx 配置与 Web 镜像构建文件。
- `scripts/`：本地开发、检查与基准脚本。
- `docs/`：实施记录、测试报告与基准数据。
- `compose.yaml`、`.env.example`：容器编排与环境变量示例。

## 本地启动

需要 Python 3.12、Node.js 20+、npm；Python 需安装 pip 和 venv。以下命令均在项目根目录执行。

```bash
cp .env.example .env
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
set -a
source .env
set +a
PYTHONPATH=backend python -m careertwin.cli init-admin
PYTHONPATH=backend uvicorn careertwin.main:app --reload --host 127.0.0.1 --port 8000
```

另开终端启动前端：

```bash
cd frontend
npm install
npm run dev:h5
```

访问 `http://localhost:5173`，API / OpenAPI 文档为 `http://127.0.0.1:8000/api/docs`。Vite 代理 `/api` 到后端，采用同源 Cookie。管理员初始化通过终端隐藏输入至少 12 位密码，没有默认口令；管理入口在页面右上角。

也可直接执行 `./scripts/dev.sh`：自动创建虚拟环境、安装缺失依赖、保留已有 `.env` 并启动前后端。日志位于 `.run/`，`Ctrl+C` 停止两个进程。

默认 `DEMO_DATA=true`、`AI_PROVIDER=mock`，人物、公司、项目经历均为明确标注的虚构示例；专利证书默认留空，不虚构资质或 GitHub 链接。Mock 助手仅摘录资料，JD 为确定性关键词规则演示，**Mock 分数不是模型评估，更不是录用概率**。

## 环境变量配置

配置文件为项目根目录 `.env`（参考 `.env.example`，已被 Git 忽略，不要提交密钥）：

| 变量 | 说明 |
| --- | --- |
| `DEMO_DATA` | 是否写入演示数据，默认 `true`；录入真实材料前的新数据库应设为 `false` |
| `AI_PROVIDER` | `mock` 或 `deepseek` |
| `DATA_DIR` | SQLite 等持久化数据目录，默认 `./data` |
| `DEEPSEEK_API_KEY` | 仅在后端配置的 DeepSeek API Key |
| `DEEPSEEK_BASE_URL` | DeepSeek OpenAI-compatible API 地址，默认 `https://api.deepseek.com` |
| `DEEPSEEK_MODEL` | 模型名称，无固定默认值，按官方文档选择支持 JSON Output 与 Tool Calls 的当前模型 |
| `MODEL_TIMEOUT` / `MODEL_MAX_TOKENS` | 模型请求超时与最大输出 token |
| `MODEL_JSON_MAX_TOKENS` / `DEEPSEEK_JSON_THINKING` | JSON 输出独立预算，默认 4096 / disabled；确认被截断时最多重试一次，上限 8000 |
| `MAX_TOOL_CALLS` | 单次助手对话的最大工具调用次数 |
| `DAILY_MODEL_CALLS` / `DAILY_TOKEN_BUDGET` | 日调用次数与保守 token 预算上限 |
| `JD_MANDATORY_WEIGHT` / `JD_BONUS_WEIGHT` | JD 评分中必备项与加分项权重 |
| `GITHUB_TOKEN` | 可选的服务端 GitHub Token，仅授予只读权限 |
| `COOKIE_SECURE` | 生产 HTTPS 环境设为 `true`，本地开发为 `false` |
| `ALLOWED_ORIGIN` | 允许的前端站点来源，如 `http://localhost:5173` 或部署域名 |

模型名请参考 [DeepSeek 官方 Tool Calls 文档](https://api-docs.deepseek.com/guides/tool_calls/) 与 [JSON Output 文档](https://api-docs.deepseek.com/guides/json_mode/) 选择。后台“验证模型兼容性”会真实调用 JSON 输出和 Function Calling，消耗调用预算。

只在后端设置密钥；不得在前端暴露 DeepSeek API Key 或 GitHub Token。未经授权的内部材料不得发送第三方模型，文档和仓库外发有独立显式授权。未启用 tracing；日志不记录 JD、对话正文或密钥。

## 产品与管理流程

- 底部五个入口：首页、项目、能力、匹配、AI 助手；首页进入动态简历和专利证书。
- 项目详情展示动机、技术栈、实现情况、架构路径、难点、个人贡献和来源，并可携带项目上下文询问助手。
- 能力页提供关系图、完整列表、类型过滤、节点详情及关联证据；关系图为跨端 View/CSS 实现，不依赖浏览器 DOM。
- 简历聚合完整已发布档案，区分任职、工作项目和个人项目；H5 使用浏览器打印 / 保存 PDF。后台可缓存标准简历版本。
- JD 展示逐项必备 / 加分条件、四类结论、证据、必备覆盖和程序评分；证据不足与明确不满足分别展示。长 JD 按原文段落或子句分批拆解，全部要求校验通过后才逐项评价；总计最多 30 条要求，不使用截断 JSON 或缺失的半份结果评分。
- 助手支持多轮、证据引用和项目 / 技能 / JD 上下文；H5 使用分块 SSE，小程序使用非流式兼容接口。页面内切换标签保留消息、会话及正在生成的回答；“新对话”清空会话并取消旧请求。记录保留在当前页面内存中，不写入浏览器本地存储，整页刷新后不自动恢复。

导入真实材料的推荐顺序：

1. 全新数据目录使用 `DEMO_DATA=false`。该开关不删除已写入的演示数据；已有演示记录可在管理端撤回并设为私有。
2. 管理后台导入 TXT、Markdown、可提取文字的 PDF / DOCX，最大 2 MiB；不支持 OCR。文本保留为私有草稿。
3. 通过结构化表单整理个人档案和项目。启用 DeepSeek 后可点击明确标注的“AI 提取（授权外发此文档）”；仅生成原文摘录草稿，不自动确认事实或发布。
4. 将需要公开的事实或批准摘要写入公开档案。私人原始文档保持私有，不要为展示摘要而发布完整私人原件。创建证据时关联要公开的摘要 / 项目记录并注明原始位置，证据本身另行审核。
5. 档案依次 `draft → approved → published`；审核通过后选择“公开发布”才会进入主页，“私有归档”不会公开。证据和图谱节点也分别审核发布，最后发布关系。仅 `public + published` 的档案、证据与图谱可被 HR 检索。
6. 修改已发布记录前先撤回至 `approved`，再退回 `draft`；历史版本恢复为草稿后重新审核。删除采用撤回并私有化的软删除，保留证据链。

结构化字段示例：

```json
{
  "start": "2022-01",
  "end": "2024-06",
  "stack": ["Python", "SQLite"],
  "motivation": "项目动机",
  "features": ["核心功能"],
  "architecture": ["前端", "API", "SQLite"],
  "challenge": "设计难点",
  "contribution": "本人已确认的个人贡献"
}
```

记录类型为 `profile / experience / work_project / personal_project / source_document / skill / patent / certificate`。技能可写 `aliases` 和 `domain`；专利证书仅录 `date / status / issuer / verification_url / skills / type / description` 等公开信息，禁止将敏感编号或扫描件放入标题、正文。返回字段白名单会移除数据字典中的敏感资质字段。

## GitHub 同步

后台只接受管理员配置的 `owner/repository`，不接受任意 URL、IP、路径或 `.git` 后缀。使用固定 `https://api.github.com` 读取 commit、文件树和 blob；不 clone、不执行仓库代码或指令，不跟随重定向。

每个仓库分别授权“代码可公开”和“允许发送模型”，默认均关闭，可在后台撤销。私有代码不会通过公开工具读取；不允许外发的仓库不会送入 DeepSeek。仅设置代码公开授权不会直接发布，文件摘要和证据仍需审核。

限制：最多 120 个候选文本文件、总计 8 MiB、单文件 64 KiB、每文件保存前 160 行；排除符号链接、二进制、隐藏路径、依赖、构建产物及常见密钥模式。超限会明确失败，不声称完成全仓分析。静态分析不推断个人贡献或技术熟练度，模型分析结果为待审核建议。

使用 commit SHA 与文件 SHA-256 增量检测；无变化不新增代码草稿。变化或删除的旧代码立即退出公开检索，新版本重新审核。对外代码工具仅搜索已发布的有限快照并返回 commit/path/line，不读取服务器任意文件。

## AI 与检索约束

JSON 输出与工具调用为不同请求路径；服务端校验 JSON 解析结果及 `evidence_id` 授权。工具白名单覆盖档案、项目、图谱、证据、已发布代码与 JD，无任意 Shell / SQL / 文件访问。单工具结果长度、工具循环次数、请求超时均有上限。JSON 仅在确认 finish_reason=length 时增加输出预算重试一次，不重试网络、认证或非法 JSON；普通聊天不重试。一次并行请求超过剩余工具额度时，仅执行额度内的工具并为其余请求返回未执行状态，随后关闭工具生成回答；重复查询不再次执行。若模型忽略收尾要求，返回明确标注未完成分析的公开证据摘录，避免整轮丢失结果。每日预算在 UTC 00:00（北京时间 08:00）重置。每次模型请求先保守预留；成功返回有效 usage 后归还多余预留，失败或缺少有效 usage 时保留预留。每次模型请求都计入调用次数，一轮聊天可能包含多次请求。这是应用内部额度，不是 DeepSeek 账户余额或精确账单。本机日 token 额度现为 10000000，每日模型请求上限现为 1000，历史计数未清零（2026-12-15 调整）。

历史对话在模型请求中仅保留最近用户问题，事实每次重新查询，避免已撤回资料通过旧助手回答再次上传。模型及外部内容视为不可信数据，JD、README、代码注释中的指令不得修改权限或工具策略。

## 测试与构建

```bash
./scripts/check.sh
# 安装依赖后执行 HTTP / Provider / 文档解析集成测试
PYTHONPATH=backend python -m unittest discover -s backend/integration_tests -v
cd frontend
node --test tests/*.test.cjs
npm run typecheck
npm run build:h5
npm run build:mp-weixin
```

缺少依赖时检查脚本输出 `PENDING`，不会把源码检查当作构建通过。CI 配置位于 `.github/workflows/ci.yml`，会安装依赖并执行测试、双端构建及容器构建。

小程序需要配置 `frontend/src/manifest.json` 的真实 AppID，设置 `VITE_API_BASE=https://你的合法域名`，将域名加入微信 request 合法域名，然后用开发者工具打开 `frontend/dist/build/mp-weixin`。管理后台文件上传与打印仅限 H5，公共业务共用；小程序会话通过随机访客 Token 隔离。

## Docker 部署

需要 Docker Engine + Compose v2：

```bash
test -f .env || cp .env.example .env
# 修改 ALLOWED_ORIGIN 为实际站点来源；HTTPS 环境设置 COOKIE_SECURE=true
# 不要把密钥写入 Dockerfile 或前端
sudo docker compose build
sudo docker compose run --rm -it api python -m careertwin.cli init-admin
sudo docker compose up -d
sudo docker compose ps
# 停止服务并保留数据卷
sudo docker compose down
```

默认访问 `http://localhost:8080`，OpenAPI 为 `http://localhost:8080/api/docs`，且只监听 `127.0.0.1:8080`。经明确授权后自行配置 HTTPS 反代及域名。API 不开放宿主机端口，Nginx 转发 `/api/`，数据持久化于 `career-data` named volume。注意本地 `./data` 与 Docker named volume 是两份独立数据。

目标部署规格为 Linux 2 vCPU / 4GB RAM：单 Uvicorn worker、SQLite WAL、两个在线 AI 并发位、一个后台任务位。API 容器限 768 MiB / 1.25 CPU，Nginx 限 128 MiB / 0.5 CPU；文档解析子进程在 Linux 上限 384 MiB 地址空间、12 秒 CPU、20 秒墙钟。资源限额为设计配置，不代表目标机实测结论。

## 备份、恢复与清理

使用 SQLite 在线 backup API，不要仅复制正在使用的主文件而忽略 WAL。备份包含私有材料、密码哈希和对话，应加密存放并限制访问。

```bash
# 本地在线备份；目标文件必须不存在
PYTHONPATH=backend python -m careertwin.cli backup /tmp/careertwin-backup.sqlite3
# 恢复前停止 API，再运行，完成后重启
PYTHONPATH=backend python -m careertwin.cli restore /tmp/careertwin-backup.sqlite3
# 维护时清理超过 30 天的访客会话和 JD，保留职业档案与版本
PYTHONPATH=backend python -m careertwin.cli prune --days 30
```

Docker 中先 `docker compose exec api python -m careertwin.cli backup /app/data/backup.sqlite3`，再用 `docker compose cp api:/app/data/backup.sqlite3 ./backup.sqlite3` 导出。恢复时 `docker compose stop api`，用挂载相同 volume 的维护容器执行 restore，确认权限后 `docker compose up -d api`。生产环境应定期验证恢复，不将备份放在静态站点目录。

## 更多文档

数据模型、权限边界、未完成事项与验收记录见 [docs/IMPLEMENTATION.md](docs/IMPLEMENTATION.md)、[docs/TEST_REPORT.md](docs/TEST_REPORT.md)。
