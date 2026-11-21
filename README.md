# AINews · 新闻事件智能解析系统

软件课程设计项目（电信 2401 班）。B/S 架构：上传新闻 PDF → MinerU 解析 → Prompt 驱动大模型按范式抽取事件 → 时间线摘要 + 事件分析报告 → 可视化与导出。

## 技术栈

| 层 | 选型 |
|---|---|
| 前端 | Vue 3 + Vite + Element Plus + ECharts |
| 后端 | Python 3.11 + FastAPI + SQLAlchemy |
| 数据库 | MySQL 8.0（utf8mb4） |
| 缓存/队列 | Redis + RQ |
| 文档解析 | MinerU 2.7.6（pipeline 后端，CUDA 加速） |
| 大模型 | 阿里云百炼 · 通义千问（OpenAI 兼容接口） |
| 部署 | Nginx + Uvicorn |

## 目录结构

```
AINews/
├─ app/            后端应用（api / service / model / pipeline / worker）
├─ web/            前端工程（Vue 3 + Vite）
├─ env/            本地运行环境（Python/Node/MySQL/Redis/Nginx/MinerU，不入库）
├─ data/           运行数据（samples 样例、parse-out 解析产物、uploads/exports，不入库）
├─ docs/           文档
├─ tools/install/  环境安装脚本（可复现）
├─ .env.example    配置模板（.env 不入库）
└─ README.md
```

## 本地开发

运行环境就在仓库内的 `env\`，已被 `.gitignore` 排除、不会提交。所有脚本都用**自身所在位置**定位路径，整个项目目录搬移或改名后无需修改任何脚本。

```powershell
# 1) 启动 MySQL / Redis / Nginx（在自己的终端里跑，进程才会常驻）
powershell -NoProfile -ExecutionPolicy Bypass -File .\env\start-all.ps1

# 2) 另开一个窗口，激活环境（python / node / mysql / redis / nginx 进 PATH）
. .\env\env.ps1

# 3) 随时自检
powershell -NoProfile -ExecutionPolicy Bypass -File .\env\check-env.ps1

# 4) 收工
powershell -NoProfile -ExecutionPolicy Bypass -File .\env\stop-all.ps1
```

配置：复制 `.env.example` 为 `.env` 并填写 `DASHSCOPE_API_KEY`（本地已配置，`.env` 不入库）。

MinerU 调用（后端按此封装 subprocess，注意继承 `env.ps1` 里的环境变量）：

```powershell
env\python-mineru\Scripts\mineru.exe -p 输入.pdf -o 输出目录 -b pipeline -d cuda -l ch --source modelscope
```

## 说明

- `.env`、`env/`、`data/` 均已在 `.gitignore` 中排除，请勿提交密钥与运行数据。
- 服务进程跟随启动它的终端窗口存活；收工请执行 `stop-all.ps1`。
- 环境明细（版本、端口、账号、踩坑）见 [`docs/环境安装清单_2026-11-17.md`](docs/环境安装清单_2026-11-17.md)。
- 课程设计进度：第 11 周完成环境搭建与方案论证，第 13 周起进入编码。
