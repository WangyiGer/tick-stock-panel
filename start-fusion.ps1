[CmdletBinding()]
param(
    [switch]$NoBrowser
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
# stock-monitor 与 TSP 同级；项目搬迁（E:→K:）后自动跟随，不再写死盘符
$StockRoot = if ($env:STOCK_MONITOR_DIR) { $env:STOCK_MONITOR_DIR } else { Join-Path (Split-Path -Parent $Root) 'stock-monitor' }
$StockPort = 8000
$FusionUrl = 'http://127.0.0.1:3011/fusion'

function Test-Listen([int]$Port) {
    return [bool](Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
}

$stockReady = Test-Listen $StockPort
if (-not $stockReady) {
    $stockPython = Join-Path $StockRoot '.venv\Scripts\python.exe'
    if (Test-Path $stockPython) {
        Write-Host '正在启动 stock-monitor（8000）...'
        $stockLogDir = Join-Path $StockRoot 'backend'
        New-Item -ItemType Directory -Force -Path $stockLogDir | Out-Null
        $stockArgs = @('-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', [string]$StockPort)
        Start-Process -FilePath $stockPython -ArgumentList $stockArgs -WorkingDirectory (Join-Path $StockRoot 'backend') -RedirectStandardOutput (Join-Path $stockLogDir 'uvicorn-dev.log') -RedirectStandardError (Join-Path $stockLogDir 'uvicorn-dev.log.err') -WindowStyle Hidden | Out-Null
        for ($i = 1; $i -le 30; $i++) {
            Start-Sleep -Seconds 2
            if (Test-Listen $StockPort) { $stockReady = $true; break }
        }
        if (-not $stockReady) {
            Write-Warning 'stock-monitor 未在 60 秒内监听 8000；融合页数据仍可读，但外链会打不开。'
        }
    } else {
        Write-Warning "stock-monitor 虚拟环境不存在：$stockPython"
    }
} else {
    Write-Host 'stock-monitor 已在运行：http://127.0.0.1:8000'
}

& (Join-Path $Root 'start-tsp.ps1') -NoBrowser:$NoBrowser

if (-not $NoBrowser) {
    Write-Host "融合页：$FusionUrl" -ForegroundColor Green
}
