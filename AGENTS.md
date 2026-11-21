# AINews · 项目约定

> 开始任何任务前先完整读完；我的口头要求与本文件冲突时，以本文件为准。
> 本文件既写**本项目特有**的技术约定，也写**我怎么和你配合**的规则。

## 项目是什么

上传新闻 PDF → MinerU 解析为 Markdown → 通义千问按范式抽取事件 → 时间线摘要 + 事件分析报告 → 可视化与导出。
软件课程设计项目，当前阶段：W13 编码（环境与方案已在 W11 完成）。

## 技术栈与版本

Vue 3 + Vite + Element Plus + ECharts ｜ FastAPI + SQLAlchemy + PyMySQL ｜ MySQL 8.0.29（utf8mb4）
｜ Redis 5 + RQ ｜ MinerU 2.7.6（pipeline 后端、CUDA）｜ qwen-plus（百炼 OpenAI 兼容接口）｜ Nginx + Uvicorn

## 目录

- `app/`：`api`（路由/校验）、`service`（业务）、`model`（ORM）、`pipeline`（解析与抽取）、`worker`（异步任务）
- `web/`：前端工程
- `env/`：运行环境（Python/Node/MySQL/Redis/Nginx/MinerU），**不入库**
- `data/`：运行数据（`samples` 样例、`parse-out` 解析产物、`uploads`、`exports`），**不入库**
- `docs/`、`tools/install/`：文档与可复现安装脚本
- `plans/`：每个阶段的编码总计划（当前 `W13-编码计划.md`），步骤进度在此维护

## 常用命令

```powershell
# 每个新开的 PowerShell 窗口都要先放开本窗口的执行策略，否则 .ps1 会被拒绝
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

.\env\start-all.ps1                      # 起 MySQL / Redis / Nginx
. .\env\env.ps1                          # 激活环境（后端、MinerU 必须先执行）
.\env\check-env.ps1                      # 自检
.\env\stop-all.ps1                       # 收工

uvicorn app.main:app --reload --reload-dir app --port 8000
python -m app.worker.run                  # 异步 worker（单进程，勿提高并发）
cd web; npm run dev
pytest -q
```

> `--reload-dir app` 必须带上：默认只监听整个项目根，会去扫 `env/`（12 GB）和 `data/`，
> 启动慢，而且 MinerU 往 `data/parse-out/` 写结果时会触发后端无故重启。

**执行策略说明**：本机默认是 `Restricted`，直接 `.\env\env.ps1` 会报“禁止运行脚本”。
两种解法，任选其一：

- 当前窗口放开：`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`（只影响本窗口，关掉即恢复）；
- 用子进程跑：`powershell -NoProfile -ExecutionPolicy Bypass -File .\env\xxx.ps1`。

不要修改机器级或 CurrentUser 级策略，除非用户明确要求。

## 硬性规则

1. **不提交** `env/`、`data/`、`.env`（已在 `.gitignore`）；不要把密钥写进任何入库文件。
2. **不写死绝对路径**：脚本用 `$PSScriptRoot` 推导，配置项放 `.env`。项目目录可整体搬移。
3. **调用 MinerU 必须继承 `env.ps1` 的环境变量**：`MINERU_TOOLS_CONFIG_JSON`、`YOLO_CONFIG_DIR`、
   `MODELSCOPE_CACHE`。缺了会去用户目录找模型，或写 `AppData` 被沙箱拒绝。
4. **后端分层**：`api` 只做参数校验与路由，业务写 `service`，ORM 放 `model`，解析/抽取放 `pipeline`，
   耗时任务放 `worker`。不要在路由里写业务逻辑。
5. **数据库只走 SQLAlchemy**，不手写拼接 SQL；结构变更写迁移脚本。
6. 每次改动都要能独立回滚，提交信息说明「为什么」，不是「改了什么」。

## 事件抽取的两条已知结论（来自实测）

- **`evidence` 不能做严格字符串匹配**：先 `normalize`（去空白与标点、转小写）再做包含判断；
  匹配失败时降低置信度，**不要丢弃事件**。
- **`importance` 必须给 1–5 的具体判据**（如 1=常规通报、3=区域性影响、5=全国性重大政策），
  否则模型恒填 1，时间线排序没有区分度。

## 验收标准

- 改完 `pytest -q` 全绿、`cd web; npm run build` 通过。
- 涉及解析链路时，用 `data\samples\sample.pdf` 跑通「上传 → 解析 → 入库」。

## 资源约束

- 本机可用内存约 3 GB：MinerU 只用 GPU 模式，并发固定为 1。
- 服务进程跟随启动它的终端窗口；在对话里启动的进程会在会话结束时回收。

## 和我协作的方式

我的编程基础比较薄，请按这个节奏来：

- **动手前先说明**：用中文讲清打算怎么做、要改哪些文件。单文件、明确的小修，先说一句就可以动手；
  多文件、结构性、不可逆的改动（改表结构、动 `env\`、批量改名），必须先说明并等我确认。
- **一次只做一件事**：改动范围尽量小，不「顺便优化」无关代码。
- **报错先解释**：先说清原因（哪个文件、哪一行、为什么），再给方案；不要边猜边改。
- **有多个方案时给推荐**：推荐一个 + 一句话取舍理由，不要让我做技术选型考试。
- **我看不懂的代码**：用一句话讲清它在干什么。
- **不确定时选最小可行方案**：先跑通，把「以后可以怎么升级」写在后面。

## 交付格式（每次改完东西）

用中文给我这四项，缺一不可：

1. **改了什么**：涉及哪些文件，各自改了什么
2. **为什么**：思路一句话
3. **怎么验证**：具体命令 / 页面操作步骤 / 测试命令
4. **有什么风险**：可能影响到的其他功能

**没实际跑通，不要说「已完成」**；跑不通就说到哪一步、报什么错。

## 绝对不要做

- 删除或重命名我没提到的文件
- 大规模重构、一次性生成整个项目
- 偷偷改配置文件、数据库、CI 配置
- 在同一个回答里塞进好几个不相关的改动
- 改动 `env\` 或 `tools\install\` 前先告诉我改什么、为什么，安装依赖、改端口、重装组件都属于此类；得到同意后再动，不要静默修改。
