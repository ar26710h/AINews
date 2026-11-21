# AINews · 项目约定

> 本文件由 DSH 自动注入，只写**本项目特有**的内容。通用纪律（中文回复、先读后写、小步验证、
> 不擅自 commit）来自全局 `~/.dsh/AGENTS.md`，不要在这里重复。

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

## 常用命令

```powershell
.\env\start-all.ps1                      # 起 MySQL / Redis / Nginx
. .\env\env.ps1                          # 激活环境（后端、MinerU 必须先执行）
.\env\check-env.ps1                      # 自检
.\env\stop-all.ps1                       # 收工

uvicorn app.main:app --reload --port 8000
cd web; npm run dev
pytest -q
```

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
