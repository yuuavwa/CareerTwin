# 测试报告

执行日期：2026-12-12。所有结果对应本次实际执行；“待验证”不计为通过。最终核心检查原始输出见 [check-output.txt](check-output.txt)。

## 已通过

| 检查 | 结果 | 范围 |
| --- | --- | --- |
| `python3 -m compileall -q backend` | 通过 | 后端Python语法编译；不代替依赖导入或API启动 |
| `PYTHONPATH=backend python3 -m unittest discover -s backend/tests -v` | **24 / 24 通过** | SQLite、权限、发布审核、版本、检索、图谱、GitHub快照、JD、Agent、安全与CLI |
| `node scripts/check-frontend.mjs` | 通过 | JSON配置、五个主入口、组件存在性、禁用v-html/eval、uni.request；不代替Vue/TS编译 |
| 两项解析集成测试 `test_parsers` | **2 / 2 通过** | 中文DOCX提取；空白PDF报错并说明不支持OCR |
| 1000条合成档案本地Store基准 | 已执行 | 见下表，不代表真实数据或目标机性能 |

24项独立核心用例包括：

- 数据库迁移与演示初始化幂等；完整简历聚合；私有材料不进入全文检索。
- 导入路径穿越 / 反斜杠 / 绝对路径 / 隐藏文件 / 类型限制；默认私有草稿。
- scrypt密码、正确和伪造会话；草稿不得直接发布；审核 / 撤回 / 版本回退。
- 图谱节点、边、证据授权联动；撤回技能后图谱不残留可见关系；技术别名规范化。
- GitHub slug与路径约束；重复commit/内容不生成新增草稿；删除文件识别；密钥及二进制过滤。
- 即使代码档案被误设公开，仓库未授权仍不能检索；代码授权后可读，变更后旧版与新草稿都不可公开检索。
- JD分数确定性、必备覆盖、证据不足区分、证据ID追溯、模型虚构要求/引用拒绝。
- 访客会话隔离、多轮消息持久化、工具白名单和调用上限、模型异常不伪装成功。
- 每日预算、限流、不同周期限流互不绕过；证据撤回的摘要禁用。
- 专利敏感字段在简历与工具中均被移除；SQLite在线备份和停机恢复后完整性及记录数校验。

测试修复与每阶段范围见 IMPLEMENTATION.md。测试不证明模型语义评价必然准确，也不覆盖所有潜在恶意文档或供应链漏洞。

两项文档解析测试使用环境附带 Python 运行时：`pypdf 6.21.4`、`python-docx 1.2.0`，不是项目 requirements 的完整安装。固定的 `pypdf 7.3.1` 仍需安装后回归。

## 合成数据基准

命令：`PYTHONPATH=backend python3 scripts/benchmark.py --records 1000`。原始机器可见8逻辑CPU，Python3.12.3；30次串行采样，数据为重复文本的演示经历。输出见 [benchmark-synthetic.json](benchmark-synthetic.json)。

| 指标 | 实测 |
| --- | --- |
| 全文检索 p50 / p95 | 7.19 / 8.09 ms |
| 完整简历聚合 p50 / p95 | 4.44 / 5.89 ms |
| 当前基准进程峰值RSS | 19.49 MiB |
| 主数据库体积 | 4.43 MiB |

这些数值不包含 HTTP、FastAPI、Vue、Nginx、解析子进程、模型或网络；不能用来声称整套应用仅占19MiB，或已满足2C4G验收。

## 首次受限环境未能执行的检查（本次 Docker 复测见下方）

| 项目 | 实际阻塞 / 结论 |
| --- | --- |
| FastAPI HTTP集成测试4项 | 系统Python缺pip/venv依赖，FastAPI/httpx未安装；测试已写入 integration_tests/test_api.py，未运行 |
| httpx MockTransport Provider测试3项 | httpx缺失；已写入 test_provider.py，未运行；核心层使用假Provider测试已通过 |
| Vue/TypeScript检查、H5、小程序构建 | npm域名DNS失败；离线安装ENOTCACHED，没有dcloudio缓存；不能声称构建成功 |
| 浏览器UI和打印检查 | 前端未编译且API未启动，未进行截图、浏览器或真机验收 |
| Docker/Compose/健康检查 | Docker socket permission denied；Compose v2命令不可用，未构建/启动容器 |
| 真实GitHub同步 | 无网络和用户授权的真实仓库配置；只有本地快照/安全测试 |
| DeepSeek API兼容性与质量 | 无真实API Key；未调用模型，未验证任何特定模型名称 |
| 依赖安全审计与完整锁文件 | 依赖无法安装，未运行npm audit/pip-audit，未生成可验证lockfile |
| 真实数据与2C4G性能 | 无真实资料、无目标服务器；仅合成Store基准，不计目标机验收 |

项目没有向公网部署、修改远端分支或执行用户仓库代码。首次在联网环境运行CI和 `./scripts/check.sh` 后，应更新本报告并保留真实失败输出，修复后再宣布完整可运行/可部署验收通过。

## sudo Docker 复测（2026-12-12）

本节覆盖上表中本次已解除的限制，原始记录保留作历史；其他未执行项仍待验证。

| 检查 | 本次结果 |
| --- | --- |
| sudo Docker / Compose | Engine 29.1.3；安装 Compose 2.40.3；配置校验通过 |
| 后端镜像 | 按 requirements 完整安装并构建成功 |
| 核心测试 | 镜像内 24 / 24 通过 |
| HTTP / Provider / 解析集成 | 镜像内 9 / 9 通过，包含项目固定 pypdf 7.3.1 |
| H5 构建 | 修复空 App.vue script 后通过 |
| Compose 启动 | api、web 均 healthy；只绑定 127.0.0.1:8080 |
| HTTP 冒烟 | 首页、全部 JS/CSS、健康、公开档案/项目/简历/图谱、文档与 OpenAPI 均 200 |
| Nginx POST 转发 | JD 与聊天均 200；Mock/demo 标注及聊天证据已确认 |
| 管理权限 | 未登录 GET /api/admin/records 返回 401 |
| 浏览器视觉 / 打印 | 预览工具 host unavailable，未验证 |

前端独立 typecheck、小程序编译、锁文件与漏洞扫描、真实 GitHub/DeepSeek、备份恢复的完整容器演练、2C4G 真实资料性能仍待验证。当前只采集空闲内存快照，不作为压力测试结果。启动过程、问题修复和可复现测试命令见 IMPLEMENTATION.md。

## 真实材料录入复测（2026-12-14）

- 26 项核心测试、9 项 HTTP/Provider/文档解析集成测试通过；新增 2 项本地档案导入测试。
- DeepSeek `deepseek-flash` 真实 JSON 与 Function Calling 兼容性检查通过，只发送固定测试文本。
- Docker 持久化卷写入 64 条真实来源记录、52 条证据，全部私有草稿。真实资料重复导入新增 0 条，版本数不变，解析错误 0；公开列表、检索和简历均不包含这些私有条目。
- API 镜像重建，健康接口确认真实 provider 生效；Nginx 转发的 health/profile/projects/resume 均返回 200。保留原有演示档案，因此公开首页仍为标注的演示视图。
- 已在线备份导入前数据库，未执行恢复演练；没有执行本次前端构建、真实 JD 质量评估、GitHub 同步或目标机压测。

## 发布后主页不可见修复（2026-12-14）

26 项核心测试和 11 项集成测试通过，新增公开/私有发布、审核门禁、CSRF、私有来源与私有证据校验。前端源码检查和 Docker 中的 H5 实际构建通过，API/Web 镜像已重建并启动。

经 http://127.0.0.1:8080 实测：公开 profile 返回 1 条真实档案，projects 返回 2 条用户已发布的真实个人项目，resume 包含 24 条已审核发布的真实结构化记录，不含任何 source_document；管理记录未登录仍为 401。首页所引用的实际 JS/CSS 资源均可读取，构建 JS 已包含“公开发布 / 私有归档”新操作。全部原始材料继续保持私有，未发布的工作项目、技能和提案状态未改变。

浏览器工具返回 host unavailable，无法做视觉/点击验证；从后台返回主页的重新加载逻辑已编译部署，未声称完成浏览器交互测试。小程序本次未构建。

## 最新简历直接发布验收（2026-12-14）

28 项核心测试及 11 项集成测试通过，前端源码检查与 Docker 内 H5 实际构建通过。新增发布测试覆盖公司/个人项目分类、获奖和证书解析、联系方式不进入公开计划、原始资料私有、历史演示撤出、摘要证据与图谱权限。开发中修复了日期参数与行号参数重名，以及测试忽略资质字段白名单导致的断言错误；最终全部通过。

实际最新简历 SHA-256 与已导入源文档一致。使用真实材料在临时数据库完成全量发布预演，再备份持久化数据库并执行授权发布。公开 HTTP 验证结果：

- health 返回 provider=deepseek、demo=false。
- projects 返回 5 个公司内项目、3 个个人 GitHub 项目；公司项目有天翼云归属且无内部仓库链接，个人项目 URL 与简历一致。8 个详情接口均有公开摘要证据。
- patents 返回 2 项第一发明人已授权、4 项审查中、1 项内部提案，未混入其他历史法律状态条目。
- certificates 返回 2 项技术认证、3 项获奖和 1 项语言资格；缺失获奖日期不补造。
- resume 返回 54 条完整真实结构化记录，cached=true、demo=false，不含 source_document、电话或邮箱。
- graph 返回 54 个真实节点、53 条本人档案关联边；公开 evidence 共 54 条。
- 全部 11 份原始材料仍保持 private。演示记录保留在数据库历史，不再公开。
- Nginx 实际提供的前端页面 JS chunk 包含“公司内项目 / 个人 GitHub 项目 / 获奖记录 / 教育背景”等新版分组，首页、静态资源、公开接口均可访问。API/Web 镜像已重新部署，监听仍仅为 127.0.0.1:8080。

未重新进行浏览器视觉或微信构建/真机验证；未进行真实 API 内容质量评估、GitHub 代码同步、外部证书/法律状态查询或 2C4G 压测。发布前备份为 `/app/data/before-latest-resume-publication-20261214.sqlite3`，恢复演练本次未执行。
