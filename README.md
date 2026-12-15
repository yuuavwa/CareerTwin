# CareerTwin

**Beyond the Resume. / 不止于简历，更完整地认识我。**

一个面向单用户、小量 HR / 面试官访问的职业档案 MVP：uni-app + Vue 3 + TypeScript，FastAPI + Pydantic，SQLite WAL + FTS5，DeepSeek OpenAI-compatible Chat Completions。无需 Redis、向量数据库或独立 Agent 服务。

当前已提供前后端源代码、演示档案、审核发布后台、GitHub 增量分析、知识图谱、动态简历、JD 匹配、受限职业助手和 Docker 配置。2026-12-12 已通过 sudo Docker 构建后端镜像并启动 API，容器内 24 项核心测试及 9 项集成测试全部通过。H5 已成功编译，API 与 Nginx 容器均 healthy，首页及代理接口可访问。小程序、真实 AI 业务质量和目标机性能仍待验证。已完成的检查与剩余事项详见 [测试报告](docs/TEST_REPORT.md) 和 [实施记录](docs/IMPLEMENTATION.md)。

## 真实资料录入（2026-12-14）

最新简历已按本人授权直接发布：5 个公司内项目（含配置平台）、3 个个人 GitHub 项目、4 段任职、28 条技能摘录、7 条专利/提案（2 项第一发明人已授权、4 项审查中、1 项内部提案）、2 项技术认证、3 项获奖及 CET-6。首页、项目页和动态简历均区分公司项目与个人 GitHub 作品；首页展示资质摘要，专页分别展示专利、认证、获奖与语言资格。补充教育背景，撤出全部公开演示内容，更新简历缓存及来源证据。**以下草稿和部分发布记录是历史过程，以本段最终状态为准。**

发布依据为现有最新 Markdown 简历及专利文本；获奖日期、证书外部核验未提供时如实注明，未解析证书图片。未公开原始简历、内部季度总结、电话号码、邮箱或内部代码。本次没有新增外部模型调用。

同日发布修复：已按用户反馈，将已审核且已发布的 24 条真实结构化档案设为公开；原始文档及未发布草稿保持私有。后台现提供“公开发布 / 私有归档 / 设为公开 / 设为私有”，从后台返回主页会自动刷新。以下录入状态为首次导入时的历史记录。

已从本机 `resume-process` 离线录入 11 份文本材料（含旧简历、2022—2026 年季度记录、专利列表及现有简历输出），整理出个人档案 1 条、任职 4 条、工作项目 4 条、个人项目 3 条、技能摘录 28 条、专利/提案 11 条、认证 2 条。合计 64 条，全部为 **private / draft**，在已有管理后台审核；不自动公开私人履历、公司资料、联系方式或原始文件。技能包含复合技术条目，不代表 28 项独立熟练能力；专利数量不是有效授权数量，法律状态仅按材料记载，尚未外部核验。证书信息摘自简历，图片未解析。

已更新本地 `.env`（权限 0600，Git 忽略），启用 DeepSeek、关闭新增演示数据，并选用官方当前支持的 `deepseek-flash`。已用纯兼容性文本实际通过 JSON 输出及 Function Calling 两项检查；没有向模型发送本次私人材料。密钥不写入文档或前端。原有演示档案保留，公共首页仍显示标注的演示内容；真实档案须在后台选择公开内容并完成审核发布，私有原文继续保持私有。

可重复导入，不覆盖已有审核或编辑内容（在已安装后端依赖的环境中）：

```bash
set -a
source .env
set +a
PYTHONPATH=backend python -m careertwin.local_archive /home/hhyan/workspace/resume-process --resume 简历输出/严辉华_简历_2026.md
```

实际数据保存在正在运行的 Docker `career-data` volume，导入前已生成 SQLite 在线备份 `/app/data/before-real-import-20261214.sqlite3`；不是宿主机的空 `./data` 目录。Docker 复现命令及测试结果见实施记录。

## 本地启动

在允许联网和监听本机端口的普通终端，可直接执行 `./scripts/dev.sh`：自动创建虚拟环境、安装缺失依赖、保留已有 .env，并启动前后端。成功后访问 `http://localhost:5173`；Ctrl+C 停止两个进程，日志位于 `.run/`。首次依赖下载需要联网。此前受限执行环境无法监听本机端口；本次 sudo Docker 已能够启动 API，旧的环境限制不再代表本次容器运行结果。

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

另开终端：

```bash
cd frontend
npm install
npm run dev:h5
```

访问 `http://localhost:5173`，API / OpenAPI 文档为 `http://127.0.0.1:8000/api/docs`。Vite 代理 `/api` 到后端，采用同源 Cookie。管理员初始化通过终端隐藏输入至少 12 位密码，没有默认口令。管理入口在页面右上角。

默认 `DEMO_DATA=true`、`AI_PROVIDER=mock`，人物、公司、项目经历均为明确标注的虚构示例；专利证书默认留空，不虚构资质或 GitHub 链接。Mock 助手仅摘录资料，JD 是确定性关键词规则演示。**Mock 分数不是模型评估，更不是录用概率。**

## 产品与管理流程

- 底部五个入口：首页、项目、能力、匹配、AI 助手；首页进入动态简历和专利证书。
- 项目详情展示动机、技术栈、实现情况、架构路径、难点、个人贡献和来源，并携带项目上下文询问助手。
- 能力页提供关系图、完整列表、类型过滤、节点详情及关联证据。关系图最多展示 12 个节点，使用跨端 View/CSS，没有依赖 DOM、SVG 或浏览器图谱库。
- 简历聚合完整已发布档案，区分任职、工作项目和个人项目；H5 使用浏览器打印 / 保存 PDF。后台可缓存标准简历版本，来源改变或撤回时自动改用当前授权档案。
- JD 展示逐项必备 / 加分条件、四类结论、证据、必备覆盖和程序评分。权重通过环境配置，报告中保留规则；证据不足与明确不满足分别展示。
- 助手支持多轮、证据引用和项目 / 技能 / JD 上下文。H5 使用验证后的分块 SSE，小程序使用非流式兼容接口；不是模型原始 token 实时透传。

导入真实材料的推荐顺序：

1. 全新数据目录使用 `DEMO_DATA=false`。该开关不删除已经写入的演示数据；已有演示记录可在管理端撤回并设为私有。
2. 管理后台导入 TXT、Markdown、可提取文字的 PDF / DOCX，最大 2 MiB；不支持 OCR。文本保留为**私有草稿**。
3. 通过结构化表单整理个人档案和项目。若已启用 DeepSeek，可点击明确标注的“AI 提取（授权外发此文档）”；仅生成原文摘录草稿，不自动确认事实或发布。
4. 将需要公开的事实或批准摘要写入公开档案。私人原始文档可一直保持私有；不要为了展示摘要而发布完整私人原件。创建证据时关联要公开的摘要 / 项目记录，位置写明原始文档与页码，证据本身另行审核。
5. 档案依次 `draft → approved → published`；审核通过后选择“公开发布”才会进入主页，“私有归档”不会公开。已私有发布的条目可点击“设为公开”。证据和图谱节点也分别审核发布，最后发布关系。仅 `public + published` 的档案、证据与图谱可被 HR 检索。
6. 修改已发布记录前先撤回至 `approved`，再退回 `draft`；历史版本恢复为草稿，重新审核。删除采用撤回并私有化的软删除，保留证据链。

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

后台只接受管理员配置的 `owner/repository`，不接受任意 URL、IP、路径或 `.git` 后缀。使用固定 `https://api.github.com` 读取 commit、文件树和 blob；不 clone、不执行仓库代码或指令，不跟随重定向。可选服务端 `GITHUB_TOKEN` 使用最小只读权限。

每个仓库分别授权“代码可公开”和“允许发送模型”，默认均关闭，可在后台撤销。私有代码不会通过公开工具读取；不允许外发的仓库不会送入 DeepSeek。仅设置代码公开授权仍不会直接发布，文件摘要和证据还需审核。

限制：最多 120 个候选文本文件、总计 8 MiB、单文件 64 KiB、每文件保存前 160 行；排除符号链接、二进制、隐藏路径、依赖、构建产物及常见密钥模式。超限明确失败，不声称完成全仓分析。静态分析不推断个人贡献或技术熟练度。DeepSeek 分析为待审核建议。

使用 commit SHA 与文件 SHA-256 增量检测；没有变化不新增代码草稿。变化 / 删除的旧代码立即退出公开检索，新版本重新审核。对外代码工具仅搜索发布的有限快照，返回 commit/path/line；不会读取服务器任意文件。项目 GitHub 链接可从后台填写真实地址。

## AI 配置

只在后端设置：

```dotenv
AI_PROVIDER=deepseek
DEEPSEEK_API_KEY=your-server-side-key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=your-currently-supported-model
MODEL_TIMEOUT=30
MODEL_MAX_TOKENS=1200
MAX_TOOL_CALLS=6
DAILY_MODEL_CALLS=100
DAILY_TOKEN_BUDGET=150000
```

模型名没有固定默认值。请按 [DeepSeek 官方 Tool Calls 文档](https://api-docs.deepseek.com/guides/tool_calls/) 和 [JSON Output 文档](https://api-docs.deepseek.com/guides/json_mode/) 选择当前支持两种能力的模型；后台“验证模型兼容性”会真实调用 JSON 和 Function Calling，消耗预算。2026-12-14 已配置本地 API Key，并通过 `deepseek-flash` 的真实 JSON / Function Calling 兼容性检查；尚未评估真实 JD 和问答质量。

JSON 输出与工具调用为不同请求路径；JSON 解析和 evidence_id 服务端校验。工具白名单覆盖档案、项目、图谱、证据、已发布代码、JD；无任意 Shell / SQL / 文件访问。最多 6 次工具调用，单工具结果 10000 字符，总请求超时与单调用超时均有限；不做隐式重试。每日预算按 UTC 日期、每次请求预先保守预留（请求 JSON 字符数 + 最大输出 token），失败也计入；这是防超用的保守上限，**不是账单金额或精确 tokenizer 计量**。

未经授权的内部材料不得发送第三方模型。文档和仓库外发有独立显式授权。未启用 tracing；服务日志不记录 JD、对话正文或密钥。历史对话在模型请求中仅保留最近用户问题，事实每次重新查询，避免已撤回资料通过旧助手回答再次上传。

## 测试与构建

```bash
./scripts/check.sh
# 有依赖后单独执行 HTTP / Provider / 文档解析测试
PYTHONPATH=backend python -m unittest discover -s backend/integration_tests -v
cd frontend
npm run typecheck
npm run build:h5
npm run build:mp-weixin
```

检查脚本在缺少依赖时输出 `PENDING`，不会把源码检查当作构建通过。需要完整验收时所有 PENDING 必须清零。已提供 CI，上传到用户自己的仓库后会安装依赖执行测试、双端构建及容器构建；当前未推送远端、未运行 CI。

小程序需要配置 `frontend/src/manifest.json` 的真实 AppID，设置 `VITE_API_BASE=https://你的合法域名`，将域名加入微信 request 合法域名，然后用开发者工具打开 `frontend/dist/build/mp-weixin`。管理后台文件上传与打印仅限 H5，公共业务共用；小程序会话通过随机访客 Token 隔离。尚未用开发者工具或真机验证。

## Docker 与 2C4G 部署

已使用 `sudo docker compose up -d --build` 实际构建并启动，访问 **http://localhost:8080**，OpenAPI 为 http://localhost:8080/api/docs。API 和 Web 容器均 healthy；首页、JS/CSS 静态资源、档案/项目/简历/图谱、Mock JD 和助手已通过 HTTP 检查。当前浏览器工具不可用，尚未做视觉交互验收。

需要 Docker Engine + **Compose v2**（Ubuntu 缺少插件时可安装 `sudo apt-get install docker-compose-v2`）：

```bash
test -f .env || cp .env.example .env
# 保留已有 .env；本机容器预览设置 ALLOWED_ORIGIN=http://localhost:8080
# 修改 ALLOWED_ORIGIN 为实际站点来源；HTTPS 环境设置 COOKIE_SECURE=true
# 不要把密钥写入 Dockerfile 或前端
sudo docker compose build
sudo docker compose run --rm -it api python -m careertwin.cli init-admin
sudo docker compose up -d
sudo docker compose ps
# 停止服务并保留数据卷
sudo docker compose down
```

默认只监听 `127.0.0.1:8080`，不会直接公开到公网。经明确授权后自行配置 HTTPS 反代及域名；不要在当前环境擅自部署公网。API 不开放宿主机端口，Nginx 转发 `/api/`，数据持久化于 `career-data` named volume。**本地 `./data` 与 Docker named volume 是两份独立数据。**

架构目标：单 Uvicorn worker、SQLite WAL、两个在线 AI 并发位、一个后台任务位。API 容器限 768 MiB / 1.25 CPU，Nginx 限 128 MiB / 0.5 CPU；文档解析子进程 Linux 限 384 MiB 地址空间、12 秒 CPU、20 秒墙钟。剩余资源留给系统、缓存和维护。构建建议在开发机 / CI 完成，服务端只运行镜像。资源限额是设计配置，**不是 2C4G 实测结论**。

## 备份、恢复与清理

使用 SQLite 在线 backup API，不能仅复制正在使用的主文件而忽略 WAL。备份包含私有材料、密码哈希和对话，应加密存放且限制访问。

```bash
# 本地在线备份；目标文件必须不存在
PYTHONPATH=backend python -m careertwin.cli backup /tmp/careertwin-backup.sqlite3
# 恢复前停止 API，再运行，完成后重启
PYTHONPATH=backend python -m careertwin.cli restore /tmp/careertwin-backup.sqlite3
# 维护时清理超过 30 天的访客会话和 JD，保留职业档案与版本
PYTHONPATH=backend python -m careertwin.cli prune --days 30
```

Docker 中先 `docker compose exec api python -m careertwin.cli backup /app/data/backup.sqlite3`，再用 `docker compose cp api:/app/data/backup.sqlite3 ./backup.sqlite3` 导出。恢复时 `docker compose stop api`，用挂载相同 volume 的维护容器执行 restore，确认权限后 `docker compose up -d api`。生产环境应定期验证恢复，不将备份放在静态站点目录。

更多数据模型、权限边界、未完成事项和验收证据见 [docs/IMPLEMENTATION.md](docs/IMPLEMENTATION.md)、[docs/TEST_REPORT.md](docs/TEST_REPORT.md)。
