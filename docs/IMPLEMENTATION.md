# 实施记录

日期：2026-12-12。规范来源：根目录 AGENTS.md，已完整读取。没有使用多 Agent、向量库、Embedding、独立 Agent 服务或用户禁止的中间件。

## 初始状态与环境

目录初始只有 AGENTS.md 和环境提供的只读挂载目录，无已有业务代码。`git status --short` 返回 not a git repository，`.git` 不可写，未初始化 Git、未提交、未推送。保留规范和所有环境目录。

系统 Python 3.12.3 缺 pip / ensurepip / FastAPI / httpx；Node.js 24.20.0、npm 11.19.0。外网 DNS 无法解析 `registry.npmjs.org`，npm 离线安装无 dcloudio 缓存；Docker daemon 无权限，Compose v2 插件不可用。可运行 Python 标准库与 Node 源码检查。另发现环境随带 Python 运行时的 DOCX / PDF 解析库，用于两项解析测试，未将其误认作项目已安装依赖。

## 分阶段结果

| 阶段 | 实际代码 | 自动检查 | 状态 |
| --- | --- | --- | --- |
| 1 工程 / 页面 / 数据 | FastAPI 入口、uni-app Vue/TS 工程、8 个视图组件、演示数据、SQLite v1 迁移 | 档案与数据库测试；前端配置/路由/危险模板检查 | 代码已实现，HTTP 启动与前端编译待依赖 |
| 2 导入 / 审核 / 简历 | 文本/PDF/DOCX提取、限资源子进程、结构化表单、显式授权模型摘录、版本审核回退、完整简历聚合与缓存、GitHub受限读取与增量快照 | 导入路径、默认权限、密码会话、工作流、备份恢复、增量测试 | 核心测试通过，真实GitHub/模型未验证 |
| 3 图谱 / 检索 | 节点边表、技术别名、权限约束递归CTE、跨端关系图/列表、中文uni/bigram FTS5、有限公开代码工具 | 中文检索、图谱正确性与撤回、路径、秘密检测、代码授权测试 | 核心测试通过 |
| 4 JD / 助手 | 异步DeepSeek客户端、分开的JSON/Function Calling、证据校验、程序评分、有限工具循环、访客隔离、多轮/SSE/非流式 | 确定性分数、未知条件、预算、上限、恶意工具名、伪造引用、模型异常 | Mock/假Provider核心测试通过，真实API未验证 |
| 5 构建 / 部署 / 文档 | 双端构建脚本、Compose、Nginx、健康检查、资源限额、CLI、CI、本文及测试报告 | Python编译、24项核心测试、源码检查、2项解析测试、合成数据基准 | 正式构建/容器/目标机验收未通过执行条件 |

测试过程中修复了：证据表参数数目错误、私有记录测试误期望可公开读取、过度严格的中文全文测试断言、GitHub owner 可接受IP样式的问题、不同限流窗口互相清除、代码公开授权被档案可见性绕过、证据撤回后引用摘要继续返回、资质敏感字段经简历工具绕过、技术别名与演示节点不一致、无效模型工具参数引发非受控异常。完整回归结果见 TEST_REPORT.md。

## 架构与数据决策

- 单 FastAPI 进程，SQLite 开启 WAL / 外键 / busy_timeout；线程锁串行数据库写操作。每次连接及时关闭，不部署数据库守护进程。
- `records` 合并 profile、experiences、work_projects、source_documents、skills、patents、certificates、resumes；`kind` 保留语义，稳定 ID 不随发布变化。常用类型 / 状态 / 可见性有索引。
- GitHub 仓库 / 分析、证据、知识图谱节点 / 边、导入任务、JD 报告、聊天会话 / 消息、管理员 / 会话、每日预算、限流分别建表。JD requirements / details 存入完整报告 JSON，避免小规模场景过度拆表；报告保存当时权重、类别、证据和原因。
- `migrations` 记录已应用版本；当前 v1 SQL 可重复初始化。未来 schema 变更需要新增显式迁移版本，不能只更改 CREATE TABLE 文本。
- 版本表保留每次记录状态 / 内容快照。更新公开记录需先撤回；回退恢复为草稿。简历缓存来自完整结构化档案，当前授权集与缓存不一致时禁用缓存，防止旧缓存泄露已撤回事实。
- evidence 记录公开摘要 / 原文、文档位置、GitHub commit/path/line 及自己的审核权限。私人原件无需公开，可以发布另一个批准摘要记录并以它作为证据所属记录。
- FTS5 在保存记录时更新中文单字 / 双字与英文技术词索引，检索结果再次做授权；FTS 表中含私有索引，数据库本身不得外传。后续可在 retrieval 模块替换搜索接口，不引入 Embedding。
- 图谱查询先筛选节点、边、证据及其所属档案权限，再用临时授权边表与递归 CTE 查询最多三层。结果没有“熟练度自动推断”。技能别名归一化避免 Python/py、Vue3/Vue 3 等重复。
- 对外代码精确检索使用大小受限的已发布快照内字面量匹配；没有把不受控参数拼进 Shell / ripgrep 命令。原始仓库不落磁盘、不执行，因而没有本地仓库符号链接逃逸面。远程树仅接受普通 blob 文件，拒绝符号链接。

## 授权与资源边界

1. 所有公开档案读取同时要求 `public + published`；代码还要求仓库 `public_code`。引用证据的记录递归检查证据及来源权限；图谱边还要求两端节点与证据可见。未知 / 不存在 ID 不揭示私有内容。
2. 管理员密码 scrypt + 独立随机盐，Cookie 随机会话令牌只存哈希、8小时过期。SameSite Strict、HttpOnly，生产需启用 Secure。写操作要求自定义 CSRF header，并检查 Origin；没有允许任意来源的 CORS。
3. 访客随机令牌不可预测，服务端保存其哈希；聊天 session 与 JD report 均绑定访问者。小程序采用随机访客 header，不将管理员会话放入 localStorage。
4. 单次用户输入长度、文件大小、页面数、解压大小、后台任务位、AI并发、模型请求大小、工具结果大小、工具调用次数、HTTP超时、每日调用与保守token预算均有限。模型出错返回明确失败，不悄悄切成Mock冒充真实模型。
5. 仅管理端允许触发导入、仓库同步和模型兼容性探测。文档外发必须调用明确授权接口；仓库外发使用独立授权位。原始私有文件不会由访问者工具发送给模型。
6. 文档解析运行在受限子进程（Linux AS 384MiB、CPU12秒、墙钟20秒），没有执行上传文件。静态代码分析在线程中处理已限量文本，最多一个后台导入 / 同步任务。
7. 部署默认只绑定回环地址；API非root用户、cap_drop、no-new-privileges、Nginx请求体与速率限制、日志轮转。SQLite文件0600。TLS与生产域名由部署者明确授权后配置。
8. 模型、JD、代码注释和README一律作为不可信资料。工具名称与参数白名单在服务端执行，提示词无法授予新权限。模型引用ID必须存在且公开；这种机制校验权限和来源，不声称证明模型每句推理必然正确，仍需人工核查。

## 功能边界与待完成验收

以下内容没有被标成已完成生产能力：

- 安装项目依赖后运行 FastAPI HTTP / Provider 集成测试、H5类型检查与构建、小程序编译；在微信开发者工具配置AppID、合法域名和真机验证。
- 生成并提交 npm lockfile / Python完整依赖锁，执行 npm audit / pip-audit。当前直接依赖已固定版本，并参考官方发布页面核对存在性；没有声称完成依赖漏洞扫描。
- 在联网环境实际验证 Dockerfile/Compose/Nginx、持久化volume、健康检查和完整备份恢复流程；当前仅本地SQLite CLI备份恢复有自动测试。
- 实际授权 GitHub 仓库的首次/增量同步、API限流、授权失效和真实模型项目分析；现在通过固定快照单测，不是线上GitHub验证。
- 使用真实Key验证所选DeepSeek模型JSON与Function Calling兼容性、真实超时与费用。模型名称必须由部署者设置，项目不绑定版本。
- 导入真实2022年至今档案，人工确认个人贡献、项目归并、技能别名和图谱关系。目前归并采用表单编辑 / 退回草稿方式，没有实现自动跨文档项目实体合并算法。
- 标准简历H5打印视觉检查及浏览器导出；没有服务器PDF渲染器、定制简历或OCR。
- 图谱大规模布局优化、更多节点类型过滤、代码证据点击到GitHub具体commit行位置可继续增强；目前已显示定位数据、可复制项目链接。
- 真正2vCPU/4GB Linux上的端到端延迟、内存、并发、长时间稳定性及真实资料规模测试。`benchmark-synthetic.json`只反映当前8逻辑CPU环境的1000条合成记录、单进程Store调用。
- JD原文逐条拆解结果及结论须人工评估质量。Mock仅作流程演示；模型逐项搜索已发布全文与结构化档案、匹配节点的一层图谱、有限代码字面量快照，不保证所有语义相近条件都召回。复杂JD可能因总超时失败，应拆分。
- 当前对话上下文保留最近用户问题并重新检索事实；没有跨访客记忆、任意文件执行、用户薪酬承诺或独立Agent。

## 后续可复现验收

```bash
# 项目依赖安装后
./scripts/check.sh
PYTHONPATH=backend python -m unittest discover -s backend/integration_tests -v
cp .env.example .env
docker compose config -q
docker compose build
docker compose run --rm -it api python -m careertwin.cli init-admin
docker compose up -d
curl --fail http://127.0.0.1:8080/api/health
```

目标机检查应至少包括：关闭演示数据并导入经授权真实资料，记录总档案 / 证据 / 代码规模；使用1、2、5并发请求分别访问profile/search/graph/resume/Mock JD；记录HTTP p50/p95、错误率、容器RSS、CPU、磁盘、任务同时运行时的延迟；单独统计真实模型延迟与费用。恢复备份并复核撤回内容不可检索。任何尚未执行的项目保持“待验证”。

## 本地预览启动补充

已增加 `scripts/dev.sh`，用于普通终端的一键依赖安装和前后端启动，监听127.0.0.1:8000/5173，并检查两个服务响应。启动前检查端口权限，失败时明确退出。当前环境实际 socket.bind 返回 PermissionError(1, Operation not permitted)，因此没有启动成功，也没有可提供的运行中预览。脚本已通过 bash 语法和帮助检查；完整安装启动仍待普通终端执行。

## sudo Docker 启动尝试

按用户要求执行了 `sudo -n docker version` 与 `sudo -n docker compose version`，均在调用Docker前被sudo拒绝：当前执行环境启用 no new privileges，sudo不能提权，并报告沙箱内/etc/sudo.conf所有者映射异常。没有更改宿主机sudo配置，没有构建镜像或启动容器。已创建仅含演示/Mock配置的本地.env（0600，Git忽略），ALLOWED_ORIGIN为http://localhost:8080。宿主机普通终端可运行 `sudo docker compose up -d --build`，随后检查健康接口；这些命令尚未成功执行。

## sudo Docker 实际执行补充（2026-12-12）

本次执行环境已允许 sudo 访问 Docker Engine 29.1.3 与外网。使用 `sudo -n apt-get install -y docker-compose-v2` 安装 Compose 2.40.3；保留已有 .env，未输出密钥、未初始化默认管理员密码、未更改公网监听。根目录仍不是 Git 仓库，未提交或推送。

后端镜像 careertwin-api 已实际构建，运行单 Uvicorn worker，SQLite 使用 careertwin_career-data volume。容器内执行 24 项核心测试与 9 项 HTTP/Provider/解析集成测试全部通过（临时测试数据库，未修改在线职业档案）。真实容器 HTTP 健康、档案、项目、简历、图谱、OpenAPI、Mock JD 和 Mock 助手均返回 200；管理 records 未登录返回 401。首次在进程尚未完成启动时探测出现 connection refused，启动完成后复测正常。

测试命令：

```bash
sudo docker compose run --rm --no-deps -e DATA_DIR=/tmp/careertwin-test -v "$PWD/backend:/tests:ro" api python -m unittest discover -s /tests/tests -v
sudo docker compose run --rm --no-deps -e DATA_DIR=/tmp/careertwin-test -v "$PWD/backend:/tests:ro" api python -m unittest discover -s /tests/integration_tests -v
```

FastAPI/Starlette 测试客户端提示 httpx 将来兼容性弃用警告，当前 9 项测试通过；未为非阻塞警告更改业务依赖。真实 DeepSeek、真实 GitHub、微信真机与 2C4G 真实资料负载仍未验证。

H5 首次实际构建发现 `App.vue` 空 script setup 被 Vue 编译器判为缺少有效 template/script；已改为显式 `export default {}` 根组件。重建时遇到一次 Docker Hub TLS handshake timeout，重试恢复，依赖层命中缓存。最终 `sudo docker compose up -d --build` 成功，careertwin-api-1 与 careertwin-web-1 均 healthy。

宿主机访问 http://127.0.0.1:8080：首页、三个 JS/CSS 静态资源、/healthz、/api/health、公开档案/项目/简历/图谱、/api/docs、/api/openapi.json 均 200；经 Nginx 提交 JD 与聊天均 200，确认 Mock/demo 标签与证据引用；管理 records 未登录 401。服务保持运行，未对公网开放。管理员尚未初始化，用户可通过 README 中的交互命令设置自己的密码。

空闲瞬时 `docker stats --no-stream`：API 35.48 MiB / 768 MiB，Web 7.957 MiB / 128 MiB；仅为当前环境演示数据启动后的快照，不是并发/真实资料/2C4G 压测。浏览器预览工具返回 host unavailable，未进行视觉交互、打印检查。小程序与独立 TypeScript 检查本次未运行。


## 真实资料与 DeepSeek 配置（2026-12-14）

本次目录已有完整工程、运行中的 API/Web 容器及管理员，Git 状态仍为 not a git repository；保留所有现有文件及数据，未初始化 Git、提交、推送或开放公网。

新增 `careertwin.local_archive`：只从管理员指定的本地目录离线提取，复用限资源 PDF/DOCX 子进程；拒绝越界简历路径、跳过符号链接、隐藏路径和图片。以相对路径 + SHA-256 保存原始文档，结构化条目使用稳定 ID；重跑不覆盖已有内容与审核状态。来源发生变化时新增源文档草稿，结构化冲突留待人工归并，尚未自动更新或合并。材料中的文本不作为指令执行，不做外部模型提取或 GitHub 代码同步。

已读取用户授权的 `resume-process`：11 份源文档、1 条个人档案、4 条任职、4 条工作项目、3 条个人项目、28 条技能摘录、11 条专利/提案、2 条认证，共 64 条真实来源记录，全部 private/draft，非演示数据。简历中的正文保留原文，不推测任职月份，不新增成果数字。专利 A/B 与同名 PCT 条目合并，保留失效、审查中及内部提案状态，不把总条目数称为有效授权专利数。认证根据已有简历文本录入，没有查看/识别证书图片。结构化记录及专利有来源标识，主要摘录具有行号证据；内部提案保留源文档关联，待审核补充公开证据。未生成已确认的知识图谱关系；复合技能拆分、教育与联系方式结构化等后续人工完善，原始文本已保存。

现有演示记录未删除、未撤回；`DEMO_DATA=false` 仅禁止后续启动播种，不会清除历史演示内容。公开站点暂时保留明确标注的演示视图。用户在管理后台审核真实档案、设置允许公开的摘要并发布后，可撤回演示记录。禁止为了展示摘要而公开整份内部季度总结。

密钥仅写入忽略的 `.env`，文件权限 0600。配置 `AI_PROVIDER=deepseek`、`DEEPSEEK_MODEL=deepseek-flash`、`DEEPSEEK_BASE_URL=https://api.deepseek.com`；按 [官方当前模型文档](https://api-docs.deepseek.com/quick_start/pricing/) 选择支持 JSON / Tool Calls 的模型。真实调用 `DeepSeekProvider.probe()`，返回两项 True。兼容性检查仅使用固定 ping/JSON 文本，不含个人资料。没有修改每日预算、工具上限等资源限制；真实业务质量、费用与目标机负载仍未验证。

导入前以 SQLite 在线 backup API 备份运行中的 Docker 数据库：`/app/data/before-real-import-20261214.sqlite3`（0600，在 career-data volume，包含私人数据）。实际导入命令：

```bash
sudo docker compose run --rm --no-deps -w /tests \
  -v "$PWD/backend:/tests:ro" \
  -v /home/hhyan/workspace/resume-process:/materials:ro \
  -e PYTHONPATH=/tests api python -m careertwin.local_archive /materials \
  --resume 简历输出/严辉华_简历_2026.md
```

新增两项离线导入测试，覆盖私有默认、公开检索隔离、来源行号、重复导入、保护审核结果、越界路径、符号链接、损坏 PDF、图片跳过和专利 A/B 合并。26 项核心测试及 9 项 HTTP/Provider/解析集成测试通过。第一次检查因容器当前目录优先导入旧镜像包、以及继承刚启用的 DeepSeek 环境导致两项错误；修正为 `-w /tests -e AI_PROVIDER=mock -e DEMO_DATA=true -e DATA_DIR=/tmp/careertwin-test` 后全套通过。没有前端改动，未重跑双端构建。没有声称完成微信真机、真实代码同步或 2C4G 压测。

最终复核：对真实材料再次执行导入，新增 0 条、识别已有 64 条、版本数不变，无解析错误；64 条均保持私有草稿，52 条证据使用助手兼容的 `ev_local_*` 引用格式。后端镜像已重建并重新加载 `.env`，经 Nginx 健康接口确认 `provider=deepseek`；profile/projects/resume 公开接口均 200，均未返回本次私有记录。原有演示内容使健康接口仍返回 `demo=true`，这是保留历史演示档案的预期结果。


## 已发布档案未出现在主页的修复（2026-12-14）

现场数据库确认：真实 profile 与 23 条其他已发布结构化记录仍为 `private`；公开 profile 接口返回空列表。既有“发布”按钮仅更新 status，不变更 visibility，且主页只在首次挂载加载资料，从管理页面返回时仍使用旧数据。权限过滤本身符合规范，问题在于管理操作含义不明确和页面刷新遗漏。

新增 `Store.publish` 及管理 API `POST /api/admin/records/{id}/publish`，显式要求 visibility，仅允许 approved/published 内容操作，保留证据权限检查、版本记录、管理员认证与 CSRF 防护。管理端按钮区分“公开发布 / 私有归档”，已私有发布可直接“设为公开”，公开内容可“设为私有”。原 status 接口维持原有审核及撤回语义。主页从后台返回时重新请求公开数据，修复真实统计被硬编码为演示、空地点显示多余分隔符的问题，并将混合资料的横幅改为“包含演示档案”。

根据用户已审核发布并要求主页显示的意图，将现存已发布的 24 条真实结构化档案设为公开（profile 1、任职 4、个人项目 2、技能 5、专利 10、认证 2）。没有公开 11 份原始材料，没有发布尚处于 draft/approved 的内容。保留已有演示档案的用户状态。公开后助手可读取这些公开摘要；私有原始资料仍不进入工具或模型上下文。操作前在线备份为 `/app/data/before-publication-fix-20261214.sqlite3`。

新增 HTTP 回归用例覆盖审核前禁止发布、私有发布不可见、切为公开后 profile 可见、切回私有立即不可见、原始资料保持私有、CSRF 和私有证据阻止公开发布。26 项核心测试及 11 项集成测试通过。前端源码检查通过；实际 H5 构建和部署结果见测试报告后续记录。

最终 H5 构建通过，API/Web 镜像均已重建启动。Nginx 公开接口确认 1 条真实 profile、2 条真实项目及简历中的 24 条真实结构化记录，静态资源含新版发布按钮，管理 API 未登录仍拒绝访问。浏览器 host unavailable，未完成视觉/点击验证；详细验收见 TEST_REPORT.md。


## 最新简历完整发布（2026-12-14）

用户明确要求依据最新简历直接发布，并区分公司内项目和个人 GitHub 项目。核对宿主机最新 Markdown 与数据库来源文档 SHA-256 一致，再以该版本为唯一公开职业档案基准；专利细目沿用已导入专利文本。未调用第三方模型、未读取图片内容。

新增显式 CLI `careertwin.resume_publication --source-id <来源ID> --publish`，不会被普通导入或应用启动自动执行。解析最新简历形成完整计划，在临时数据库完成真实规模发布预演后，才在运行中的持久化卷执行；保留稳定记录 ID、审核及发布版本。操作前在线备份 `/app/data/before-latest-resume-publication-20261214.sqlite3`。该命令是本人授权后的发布操作，会替换当前对应结构化记录，不适合代替普通草稿导入；重复执行会记录新发布版本。

本次公开 54 条结构化记录：profile 1、experience 4、work_project 5、personal_project 3、skill 28、patent 7、certificate 6。公司项目为智能体沙箱与文件系统、XStoreCSI/XBS、XosFS、AI 算力与推理、配置平台；配置平台从 AI 项目附注独立归类，均标明天翼云归属，未提供内部仓库链接。个人 GitHub 项目为 fdx-proxy、istation-wechat、key-notes；保留真实仓库地址，Stable Diffusion 仍标为预留入口，不声称完成代码同步、commit 核验或商业上线。

专利按最新简历仅展示 2 项第一发明人已授权、4 项审查中、1 项内部提案。其他历史条目撤为私有，保留其原始记录与版本。证书沿用简历中的 2 项 Token 认证有效期，中英文不重复；增加网宿优秀导师、创新奖、优秀员工三项获奖及 CET-6，日期与成绩缺失时不补造。资质均标注来自材料，未宣称外部法律状态/证书核验。教育背景置于 profile；沿用旧简历且待核对的电话和邮箱继续保留在私有原文，不对外发布。

54 条公开摘要均有公开 evidence，证据属于获准公开的结构化摘要，原始来源文档仍私有；不把原件直接发布。专利摘要保留原专利文本的来源定位，其余记录附最新简历行号。知识图谱发布 54 个真实节点和 53 条本人档案关联边，使用 relates_to 表示材料记载关联，不推断熟练度。演示档案和缓存撤为私有，生成新的完整标准简历缓存。

前端首页分别展示公司项目和个人 GitHub 项目，增加专利、技术认证与获奖摘要；项目列表分组、公司归属与详情说明不再把无 GitHub 的公司项目称为演示项目。未提供的动机/架构/贡献独立字段不再堆砌“尚未补充”，具体个人研发记录保留于正文。资质页区分已授权、审查中、内部提案、认证、获奖、语言资格；动态简历按相同语义分组并显示教育信息。前端源码检查、H5 Docker 实际构建通过；28 项核心和 11 项集成测试通过。真实发布后的 HTTP 验收见 TEST_REPORT.md。


## 公网部署到 xdbcmserver（2026-12-15）

目标机 Ubuntu 24.04（2 vCPU / 2 GiB 内存、根分区剩余约 1.1 GiB），旧 Docker 镜像占用约 3.3 GiB 且 Docker Hub 不可达，因此未采用容器构建，改为轻量宿主机部署：`/opt/careertwin/venv` 运行 FastAPI（systemd `careertwin-api.service`，仅监听 127.0.0.1:8000，单 worker，MemoryMax 768M/CPUQuota 125%），宿主机 Nginx 在 80/443 提供 H5 静态站点并反代 `/api/`，配置模板见 `deploy/systemd/careertwin-api.service` 与 `deploy/nginx.server.conf`。Docker Compose 配置保留用于其他环境。

`www.justvibing.online` 的 A 记录指向该机公网 IP，已通过 certbot webroot 申请 Let's Encrypt 证书（自动续期 timer 与 deploy hook 重载 Nginx）；HTTP 除 ACME 外 301 跳转 HTTPS，HSTS/CSP 等安全头启用；`.env` 设置 `ALLOWED_ORIGIN=https://www.justvibing.online`、`COOKIE_SECURE=true`，文件仅 root/careertwin 可读。

通过本地 Docker 中 `careertwin-api-1` 的 SQLite 在线 backup API 备份并迁移现有真实数据库（79 条记录，其中 55 条公开记录、1 个管理员），保持 `DEMO_DATA=false`、`AI_PROVIDER=deepseek` 与本地一致，管理员密码哈希与本地一致，未重置或输出密码。初始误建的演示数据库已在替换前备份到 `/opt/careertwin/backups/`，线上不再展示演示数据。数据目录 `/opt/careertwin/data` 仅 careertwin 用户可读写。

公网 HTTPS 实测：首页、SPA 路由与静态资源 200；`/api/health` 返回 `provider=deepseek, demo=false`；公开 profile 1、projects 8、resume 54、graph 54 节点、patents 7、certificates 6；未登录管理接口 401；真实 DeepSeek JSON Output 与 Function Calling 兼容探针在迁移前返回两项 true。未复制本地其他 Docker 卷备份文件，未改变本地运行环境；未进行公网并发压测、浏览器视觉点击或微信小程序真机验证。


## 本机聊天预算不足修复（2026-12-15）

用户确认访问本机，补充实际提示为“今日模型调用预算已用完”。保留现场已有 Git 变更及部署文件，未改动公网服务状态。当天现场内部计量为 10 次模型请求、138744 token 预留，默认日预算 150000，剩余额度不足下一次请求的上下文预留。此计量包含本轮诊断请求，不能当作用户实际账单或全部用户用量；未清空、重置或伪造历史计数。

旧算法使用上下文 JSON 字符数 + 最大输出 token 预留，但不结算成功请求；工具传递完整重复资料及被截断的 JSON 字符串还会诱发重复检索、扩大后续预留。已修改为请求前仍原子预留，成功且 usage 为合法非负整数、total=prompt+completion 且不超过本次预留时，归还本次未使用预留；失败、usage 缺失/无效或输出被截断时继续保留预留。按预留时的 UTC 日期结算，避免跨日误扣，调用次数不退还；并发下不返还其他请求的额度。

`get_resume` 工具返回完整已发布档案目录，`list_projects` 返回精简摘要、技术栈与证据 ID；完整标准简历 API/缓存及项目详情仍保留全文。超限结果返回完整 JSON 条目和总数，不再把序列化 JSON 截成无效 preview。工具预算用尽后关闭工具进行一次回答收尾，恶意模型继续发工具请求仍被拒绝，工具上限保持 6。模型超时、连接失败、认证、余额不足、限流和格式错误分别给出脱敏提示；日志只含错误分类/HTTP 状态，不含请求、模型正文、密钥或对话。

仅本机 `.env` 的 DAILY_TOKEN_BUDGET 改为 300000；DAILY_MODEL_CALLS=100、MAX_TOOL_CALLS=6 保持原值。没有修改 DeepSeek 账户余额或重置数据库；已有字符预留无法可靠追溯，保留计量，下一 UTC 日自然重置。默认示例配置保留 150000，部署者可按需求设定。

31 项核心测试、13 项集成测试通过，包括 usage 结算、并发预留保护、失败保留额度、错误脱敏、结构化工具目录及预算用尽收尾。Docker API 镜像已重建并加载新配置；没有前端改动，未重复前端构建。实际 HTTP 聊天复测结果见 TEST_REPORT.md。


## 本机每日 token 上限调整（2026-12-15）

按用户明确要求，将本机 `.env` 的 DAILY_TOKEN_BUDGET 从 300000 调整为 10000000，并重建 API 容器加载环境配置、重启 Web 代理。容器内 Settings 已确认新额度生效；DAILY_MODEL_CALLS=100、MAX_TOOL_CALLS=6 保持原值，历史用量不清零。仅变更本机配置，不修改公网环境或示例默认值；未发起收费模型请求。


## SPDK 问答触发工具上限修复（2026-12-15）

用户给出原问题“说说对spdk的了解”。此前只处理“已经恰好耗尽额度”的收尾，仍在下一批并行 tool_calls 大于剩余额度时直接抛出 ProviderError，丢弃该轮已有检索结果。修改为保留完整协议：执行剩余额度内的请求、给超额请求逐一返回 not_executed，再关闭工具完成回答；单轮工具请求上限仍为 6。重复的函数名及规范化参数不再次执行，并消耗一次请求额度保证循环有界；错误/未授权工具仍不能执行。

模型忽略无工具收尾并继续发 tool_calls 时，不再触发额外执行；程序从本轮工具结果涉及且当前仍获授权的证据中选最多 3 条，返回明确标注“尚未完成完整分析”的直接摘录，未查明部分说明无法确认。最终模型答案的证据 ID 仍执行服务端授权校验。过大的/畸形工具批次仍作为格式异常拒绝，不把任意模型内容当授权。

为技术关键词（最多 3 个）添加当前公开档案预检索，最多携带 3 条匹配摘要及其公开证据，不使用私有原件。SPDK 提案因此可直接出现在授权上下文中。工具 schema 增加用途、真实 ID 来源及必需参数，避免把项目名当 ID 或在空文档/代码库反复检索。图谱等超限结构保留完整节点条目及类型/总数，不再误返回空的“总数0”。

新增测试覆盖并行批次超额只执行可用部分并正确配对所有工具响应、重复查询只执行一次、模型拒绝收尾时的有界摘录、SPDK 关键词预检索不包含私有来源。34 项核心及 13 项集成测试通过，API 镜像重建。用真实 DeepSeek 对用户原问题复测：工具批次为 3 + 2 + 1，随后 tools 关闭并正常回答，6 次工具请求、2 条证据引用、约 7.6 秒；这是一次真实样本，不是稳定性或并发测试。每日 token 10000000、模型请求 100、工具上限 6 保持不变。未修改数据发布状态、前端或公网环境。


## 新对话竞态与切换标签丢失聊天修复（2026-12-15）

用户先报告点击“新对话”后出现 `can't access property text, h.value[e] is undefined`，随后补充切换其他标签再返回时聊天记录丢失。原 ChatView 在本地持有会话、消息和 loading，并在流式回调中按 messages[index] 修改回复：清空数组后旧回调访问失效下标，旧请求的完成/失败/finally 也可能污染新会话；标签切换的 v-if 则直接卸载组件并销毁这些状态。

新增 `createChatState`：以请求代次隔离所有增量、完成、错误和 finally 回调，引用稳定的回复对象；新对话先使旧代次失效，再 best-effort 取消请求并清空消息、会话 ID、输入、错误及 busy。H5 通过 AbortController 取消 fetch/SSE，小程序通过 RequestTask.abort 取消 uni.request。网络取消不保证模型服务端已停止处理或不会计费，因此状态隔离并不依赖取消是否成功。状态所有权移至 index 页面，ChatView 只展示注入的状态；普通标签切换保持状态并允许后台回答完成，页面真正卸载时才 dispose。经项目/技能/JD 明确打开新上下文仍按原产品行为重置会话。

没有将访客对话写入 localStorage/sessionStorage，也不自动恢复整页刷新后的历史；本次保证同一页面内各一级入口切换的会话连续性。未修改后端会话权限、模型配额、原始材料或公网环境。

新增 8 项 Node/Vue 回归测试，使用真实 ChatView SFC 编译与 Vue renderer 验证按钮事件、组件卸载/重新挂载；验证新对话取消、旧增量/成功/错误/finally 隔离、新会话 ID 保持、H5 与小程序取消链路、切换标签期间完成后续聊。CI 纳入 `node --test tests/*.test.cjs`。8 项测试、Vue/TypeScript 类型检查及 H5/小程序构建通过。类型检查中修正 uni.request 的 unknown 输入边界类型，确保回调重载返回 RequestTask。

依赖安装第一次使用 legacy Docker builder 约 3 分钟后完成；为避免重复下载，最终使用 Compose 现有依赖缓存构建检查镜像。没有更换依赖版本或引入浏览器测试依赖。实际页面部署与资源检查见 TEST_REPORT.md。


## JD 匹配模型输出截断修复（2026-12-15）

现场配置 MODEL_MAX_TOKENS=1200，JD 解析与逐项评价此前也使用这个聊天输出预算；长 JD 要复制原文为 JSON，且 DeepSeek 当前模型默认启用思考，输出预算容易不足。依据 [官方 JSON Output 文档](https://api-docs.deepseek.com/guides/json_mode/) 和 [思考模式文档](https://api-docs.deepseek.com/guides/thinking_mode/) 增加独立配置 MODEL_JSON_MAX_TOKENS（默认4096）及 DEEPSEEK_JSON_THINKING（默认disabled，仅影响 JSON 请求）。普通聊天输出预算、思考参数及工具流程不变。

新增 OutputTruncatedError，只在 finish_reason=length 时触发一次 JSON 重试，输出预算最多增加到8000；网络、认证、限流和非法 JSON 不自动重试，普通聊天不重试。任何被截断的响应即使刚好是可解析 JSON 也不接受，不生成半份匹配指数。请求前预留使用实际本次输出上限，重试仍受日调用/日token/总超时约束。连续截断返回明确错误；日志只有模式及额度，没有 JD 或模型正文。

JD 原文按不超过1800字符的段落/子句分批提取，保留所有原文及末尾，不按任意字符硬切无边界的超长单项；无自然分界的长单项返回分行提示。将前一段的职责/必备/加分标题作为分类背景，每条要求必须是当前段的连续原文。全量拆解并校验后才执行逐项评价与计分，重复要求去重，总计超过30项时明确要求分批，不静默截掉尾项。逐项评价要求理由简短，证据 ID、权限及四种分类仍由服务端验证；评分规则未修改。

新增边界测试覆盖 JSON/聊天预算隔离、非思考请求参数、截断后一次有上限重试、连续截断拒绝残缺结果、HTTP失败不重试、长JD全段保留、加分背景跨段、后续段伪造要求在评价前拒绝。36 项核心、16 项集成测试通过。真实 DeepSeek 以明确的测试 JD 验证成功，解析8条要求（7必备、1加分），所有引用均属已发布授权证据，约9.4秒。随后用户指定 `/tmp/test_jd.txt`（844字符），经更新后的本机 HTTP 接口复测成功：17条细分要求，12条必备、5条加分，约17.0秒；原文15条编号项均在报告中有对应内容，所有证据均获授权。完整复测报告保存于 `/tmp/careertwin-jd-verification.json`（0600），未写入 Git。本次测试不代表模型质量或目标机性能验收。

只更新本机后端及配置示例，不修改职业档案、每日10000000 token/100次模型请求/6次工具上限、前端或公网环境。部署后的真实匹配接口结果见 TEST_REPORT.md。


## 每日模型请求次数调整（2026-12-15）

用户再次遇到“今日模型调用次数已达上限”。现场确认计数为100/100次、654784/10000000 token；属于请求次数而非token预算耗尽。JD解析及逐项评价均分别计为模型请求，故100次不足以覆盖多次完整JD分析与聊天。将仅本机 `.env` 的 DAILY_MODEL_CALLS 调整为1000，重建API容器加载环境变量并重启Web代理。容器内确认1000次/10000000 token/6次工具请求；原有100次和654784 token记录完全保留，可用次数为900。没有收费模型测试、未重置用量或修改公网及示例默认值。本次仅配置修改，未重复代码测试。


## GitHub 同步前复核（2026-12-15）

按用户明确授权，将当前工作区代码、回归测试、CI、部署模板和文档一并提交至既有 origin/main（yuuavwa/CareerTwin）。提交前 fetch 确认本地基线与远端一致，保留全部既有修改。复核36项核心、16项集成、8项前端测试及类型检查通过；扫描待提交文本未发现 API Key、GitHub Token、私钥或凭据 URL。`.env`、SQLite数据及备份由忽略规则排除，原始个人材料在工作区外，均不进入提交。没有重新部署公网或清空数据。
