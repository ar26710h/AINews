r"""生成运行时脚本（UTF-8 with BOM，供 Windows PowerShell 5.1 正确解析中文）。"""
import os

ROOT = r"D:\DSHworkspace\AINews\env"

ENV_PS1 = r"""# 环境激活脚本：在项目根目录执行  . .\env\env.ps1
$env:ENV_ROOT = 'D:\DSHworkspace\AINews\env'
$env:PATH = "$env:ENV_ROOT\node;$env:ENV_ROOT\python-venv\Scripts;$env:ENV_ROOT\mysql\bin;$env:ENV_ROOT\redis;$env:PATH"
$env:NPM_CONFIG_REGISTRY = 'https://registry.npmmirror.com'
$env:NPM_CONFIG_CACHE = "$env:ENV_ROOT\npm-cache"
$env:NPM_CONFIG_USERCONFIG = "$env:ENV_ROOT\npmrc"
$env:PIP_INDEX_URL = 'https://pypi.tuna.tsinghua.edu.cn/simple'
$env:UV_CACHE_DIR = "$env:ENV_ROOT\pip-cache"
$env:DATABASE_URL = 'mysql+pymysql://news:news123@127.0.0.1:3306/newsdb?charset=utf8mb4'
$env:REDIS_URL = 'redis://127.0.0.1:6379/0'
$env:MINERU_PYTHON = "$env:ENV_ROOT\python-mineru\Scripts\python.exe"
Write-Host "[env] python / node / mysql / redis 已加入 PATH" -ForegroundColor Green
Write-Host "[env] DATABASE_URL = $env:DATABASE_URL" -ForegroundColor DarkGray
"""

START_PS1 = r"""# 一键启动 MySQL / Redis / Nginx（绿色版，后台进程）
$ErrorActionPreference = 'SilentlyContinue'
$R = 'D:\DSHworkspace\AINews\env'
$LOG = "$R\logs"
New-Item -ItemType Directory -Force -Path $LOG | Out-Null

function Test-Port([int]$p) {
    $c = New-Object System.Net.Sockets.TcpClient
    try { $c.Connect('127.0.0.1', $p); return $true } catch { return $false } finally { $c.Close() }
}

if (-not (Test-Port 3306)) {
    Start-Process -FilePath "$R\mysql\bin\mysqld.exe" -ArgumentList "--defaults-file=$R\my.ini" `
        -WindowStyle Hidden -RedirectStandardError "$LOG\mysqld-err.log" -RedirectStandardOutput "$LOG\mysqld-out.log"
    Write-Host "[start] mysqld ..." -ForegroundColor Yellow
} else { Write-Host "[skip] MySQL 已在 3306 运行" -ForegroundColor DarkGray }

if (-not (Test-Port 6379)) {
    Start-Process -FilePath "$R\redis\redis-server.exe" -ArgumentList "$R\redis\redis.windows.conf" `
        -WorkingDirectory "$R\redis" -WindowStyle Hidden
    Write-Host "[start] redis-server ..." -ForegroundColor Yellow
} else { Write-Host "[skip] Redis 已在 6379 运行" -ForegroundColor DarkGray }

if (-not (Test-Port 80)) {
    Start-Process -FilePath "$R\nginx\nginx.exe" -ArgumentList "-p", "$R\nginx", "-c", "$R\nginx\conf\nginx.conf" `
        -WorkingDirectory "$R\nginx" -WindowStyle Hidden
    Write-Host "[start] nginx ..." -ForegroundColor Yellow
} else { Write-Host "[skip] Nginx 已在 80 运行" -ForegroundColor DarkGray }

Start-Sleep -Seconds 4
Write-Host ""
& "$PSScriptRoot\check-env.ps1" -Brief
"""

STOP_PS1 = r"""# 一键停止 MySQL / Redis / Nginx
$ErrorActionPreference = 'SilentlyContinue'
$R = 'D:\DSHworkspace\AINews\env'

& "$R\nginx\nginx.exe" -p "$R\nginx" -c "$R\nginx\conf\nginx.conf" -s stop
Write-Host "[stop] nginx" -ForegroundColor Yellow

& "$R\redis\redis-cli.exe" -h 127.0.0.1 -p 6379 shutdown nosave
Write-Host "[stop] redis" -ForegroundColor Yellow

& "$R\mysql\bin\mysqladmin.exe" -h 127.0.0.1 -P 3306 -u root -pcourse123 shutdown
Write-Host "[stop] mysql" -ForegroundColor Yellow

Start-Sleep -Seconds 3
Get-Process mysqld, redis-server, nginx -ErrorAction SilentlyContinue |
    ForEach-Object { Stop-Process -Id $_.Id -Force }
Write-Host "[stop] done" -ForegroundColor Green
"""

CHECK_PS1 = r"""# 环境自检：版本 / 端口 / 连接
param([switch]$Brief)
$ErrorActionPreference = 'SilentlyContinue'
$R = 'D:\DSHworkspace\AINews\env'

function Test-Port([int]$p) {
    $c = New-Object System.Net.Sockets.TcpClient
    try { $c.Connect('127.0.0.1', $p); return $true } catch { return $false } finally { $c.Close() }
}

function Show-Port([int]$p, [string]$name) {
    $ok = Test-Port $p
    if ($ok) { Write-Host ("  {0,-12} {1,-6} LISTEN" -f $name, $p) -ForegroundColor Green }
    else { Write-Host ("  {0,-12} {1,-6} DOWN" -f $name, $p) -ForegroundColor Red }
}

function Native([string]$exe, [string]$argLine) {
    $out = cmd /c "`"$exe`" $argLine 2>&1"
    return ($out | Out-String).Trim()
}

Write-Host "=== 组件版本 ===" -ForegroundColor Cyan
Write-Host ("  Python-web    " + (Native "$R\python-venv\Scripts\python.exe" "--version"))
Write-Host ("  Python-mineru " + (Native "$R\python-mineru\Scripts\python.exe" "--version"))
Write-Host ("  Node          " + (Native "$R\node\node.exe" "--version"))
Write-Host ("  MySQL         " + ((Native "$R\mysql\bin\mysqld.exe" "--version") -replace '.*  Ver ', 'Ver '))
Write-Host ("  Redis         " + ((Native "$R\redis\redis-server.exe" "--version") -split ' ')[0..3] -join ' ')
$nginxVer = cmd /c "cd /d `"$R\nginx`" && nginx.exe -v 2>&1"
Write-Host ("  Nginx         " + (($nginxVer | Out-String).Trim()))

Write-Host "=== 端口 ===" -ForegroundColor Cyan
Show-Port 3306 'MySQL'
Show-Port 6379 'Redis'
Show-Port 80   'Nginx'

if (-not $Brief) {
    Write-Host "=== 连接测试 ===" -ForegroundColor Cyan
    & "$R\python-venv\Scripts\python.exe" -c "import pymysql;c=pymysql.connect(host='127.0.0.1',user='news',password='news123',database='newsdb');print('  MySQL  OK', c.get_server_info());c.close()" 2>&1
    & "$R\redis\redis-cli.exe" -h 127.0.0.1 ping 2>&1 | ForEach-Object { Write-Host "  Redis  $_" }
    Write-Host "=== MinerU ===" -ForegroundColor Cyan
    if (Test-Path "$R\python-mineru\Scripts\mineru.exe") {
        Write-Host "  mineru.exe   已安装 (2.7.6 pipeline)" -ForegroundColor Green
        $tv = (& "$R\python-mineru\Scripts\python.exe" -c "import torch;print('torch',torch.__version__,'cuda',torch.cuda.is_available())" 2>&1 | Out-String).Trim()
        Write-Host "  $tv"
        if (Test-Path "$R\home\mineru.json") { Write-Host "  模型配置     env\home\mineru.json" -ForegroundColor Green }
        $m = Get-ChildItem "$R\home\modelscope" -Recurse -File -ErrorAction SilentlyContinue | Measure-Object Length -Sum
        Write-Host ("  模型体积     {0:N1} GB" -f ($m.Sum / 1GB))
    }
    else { Write-Host "  mineru 未安装" -ForegroundColor Red }
}
"""

DOTENV = r"""# 后端配置模板，复制为 .env 后填真实值（.env 不要提交到仓库）
APP_NAME=新闻事件智能解析系统
DEBUG=true
SECRET_KEY=change-me-to-a-random-string

# 数据库（与 env\start-all.ps1 启动的 MySQL 对应）
DATABASE_URL=mysql+pymysql://news:news123@127.0.0.1:3306/newsdb?charset=utf8mb4

# Redis / 任务队列
REDIS_URL=redis://127.0.0.1:6379/0

# 阿里云百炼（OpenAI 兼容模式）
DASHSCOPE_API_KEY=sk-填入你的Key
LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_MODEL=qwen-plus

# MinerU
MINERU_PYTHON=D:\DSHworkspace\AINews\env\python-mineru\Scripts\python.exe
MINERU_DEVICE=cuda
MINERU_MODEL_SOURCE=modelscope

# 存储路径
UPLOAD_DIR=D:\DSHworkspace\AINews\data\uploads
EXPORT_DIR=D:\DSHworkspace\AINews\data\exports
MAX_UPLOAD_MB=50
"""

FILES = {
    os.path.join(ROOT, "env.ps1"): ENV_PS1,
    os.path.join(ROOT, "start-all.ps1"): START_PS1,
    os.path.join(ROOT, "stop-all.ps1"): STOP_PS1,
    os.path.join(ROOT, "check-env.ps1"): CHECK_PS1,
    os.path.join(ROOT, ".env.example"): DOTENV,
}

for path, content in FILES.items():
    with open(path, "w", encoding="utf-8-sig", newline="\r\n") as f:
        f.write(content)
    print("wrote", path, os.path.getsize(path), "bytes")
