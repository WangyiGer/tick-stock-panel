[CmdletBinding()]
param(
    [switch]$NoBrowser
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendPort = 3018
$FrontendPort = 3011
$LogDir = Join-Path $Root 'data\logs'
$Url = "http://127.0.0.1:$FrontendPort/login"

function Test-Listen([int]$Port) {
    return [bool](Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
}

if ((Test-Listen $BackendPort) -and (Test-Listen $FrontendPort)) {
    Write-Host "TSP 已在运行：$Url"
    if (-not $NoBrowser) { Start-Process $Url }
    exit 0
}

if ((Test-Listen $BackendPort) -or (Test-Listen $FrontendPort)) {
    Write-Host "检测到残留进程，先清理..."
    & (Join-Path $Root 'stop-tsp.ps1') -Quiet
}

New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$env:BACKEND_HOST = '127.0.0.1'
$env:BACKEND_PORT = [string]$BackendPort
$backendPython = @(
    'C:\TickStockPanelVenv\Scripts\python.exe',
    (Join-Path $Root 'backend\.venv\Scripts\python.exe')
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $backendPython) {
    throw "后端虚拟环境不存在。请确认 C:\TickStockPanelVenv 或 backend\.venv 可用。"
}
$pnpm = (Get-Command pnpm.cmd -ErrorAction SilentlyContinue).Source
if (-not $pnpm) {
    $runtimeBase = Join-Path $env:LOCALAPPDATA 'DoubaoWork\User Data\sandbox_runtime\bases'
    $pnpm = Get-ChildItem -Path $runtimeBase -Filter 'pnpm.CMD' -Recurse -Depth 4 -ErrorAction SilentlyContinue |
        Select-Object -First 1 -ExpandProperty FullName
}
if (-not $pnpm) {
    $pnpm = @(
        (Join-Path $env:ProgramFiles 'nodejs\pnpm.cmd'),
        (Join-Path $env:APPDATA 'npm\pnpm.cmd')
    ) | Where-Object { Test-Path $_ } | Select-Object -First 1
}
if (-not $pnpm) { throw "未找到 pnpm，请先安装 Node 20+ 与 pnpm。" }
$nodeDir = Split-Path -Parent $pnpm
$env:PATH = "$nodeDir;$env:PATH"

Write-Host "正在启动 TSP（首次约 40-60 秒，DuckDB 导入较慢）..."
$backend = Start-Process -FilePath $backendPython `
    -ArgumentList @('-m', 'uvicorn', 'app.main:app', '--env-file', (Join-Path $Root '.env'), '--host', '127.0.0.1', '--port', [string]$BackendPort) `
    -WorkingDirectory (Join-Path $Root 'backend') `
    -RedirectStandardOutput (Join-Path $LogDir 'backend.out.log') `
    -RedirectStandardError (Join-Path $LogDir 'backend.err.log') `
    -WindowStyle Hidden -PassThru

$frontendCmd = '"' + $pnpm + '" dev --host 127.0.0.1 --port ' + $FrontendPort + ' --strictPort'
$frontend = Start-Process -FilePath $env:ComSpec `
    -ArgumentList @('/c', $frontendCmd) `
    -WorkingDirectory (Join-Path $Root 'frontend') `
    -RedirectStandardOutput (Join-Path $LogDir 'frontend.out.log') `
    -RedirectStandardError (Join-Path $LogDir 'frontend.err.log') `
    -WindowStyle Hidden -PassThru

$ready = $false
for ($i = 1; $i -le 90; $i++) {
    Start-Sleep -Seconds 1
    if ($i % 5 -eq 0) { Write-Host "  等待中 $i/90s" }
    if ((Test-Listen $BackendPort) -and (Test-Listen $FrontendPort)) {
        $ready = $true
        break
    }
    if ($backend.HasExited -or $frontend.HasExited) { break }
}

if (-not $ready) {
    Write-Host "启动失败。后端错误日志：" -ForegroundColor Red
    Get-Content (Join-Path $LogDir 'backend.err.log') -Tail 30 -ErrorAction SilentlyContinue
    Write-Host "前端错误日志：" -ForegroundColor Red
    Get-Content (Join-Path $LogDir 'frontend.err.log') -Tail 20 -ErrorAction SilentlyContinue
    exit 1
}

$backendPid = (Get-NetTCPConnection -LocalPort $BackendPort -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1).OwningProcess
$frontendPid = (Get-NetTCPConnection -LocalPort $FrontendPort -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1).OwningProcess
@{ backend = $backendPid; frontend = $frontendPid } | ConvertTo-Json | Set-Content (Join-Path $Root '.tsp-pids') -Encoding UTF8

Write-Host "TSP 已启动：$Url" -ForegroundColor Green
if (-not $NoBrowser) { Start-Process $Url }
exit 0
