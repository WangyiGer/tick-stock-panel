[CmdletBinding()]
param(
    [switch]$Quiet
)

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$ports = @(3018, 3011)
$targets = New-Object System.Collections.Generic.HashSet[int]

function Add-Target([int]$ProcessId) {
    if ($ProcessId -gt 0 -and $ProcessId -ne $PID) { [void]$targets.Add($ProcessId) }
}

# 1) 端口监听进程，以及它的父进程（uvicorn 父进程会重新拉起子进程）
foreach ($port in $ports) {
    $conns = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    foreach ($conn in @($conns)) {
        $current = [int]$conn.OwningProcess
        for ($depth = 0; $depth -lt 3 -and $current -gt 0; $depth++) {
            Add-Target $current
            $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$current" -ErrorAction SilentlyContinue
            if (-not $proc) { break }
            $parent = Get-CimInstance Win32_Process -Filter "ProcessId=$($proc.ParentProcessId)" -ErrorAction SilentlyContinue
            if (-not $parent) { break }
            $parentName = $parent.Name.ToLowerInvariant()
            $underRoot = $parent.ExecutablePath -and $parent.ExecutablePath.StartsWith($Root, [System.StringComparison]::OrdinalIgnoreCase)
            $mentionsRoot = $parent.CommandLine -and $parent.CommandLine.IndexOf($Root, [System.StringComparison]::OrdinalIgnoreCase) -ge 0
            if ($parentName -in @('python.exe', 'pythonw.exe', 'node.exe', 'cmd.exe') -and ($underRoot -or $mentionsRoot)) {
                $current = [int]$parent.ProcessId
            } else {
                break
            }
        }
    }
}

# 2) 本目录下由启动器拉起的后端/前端进程
Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
    $_.Name -in @('python.exe', 'pythonw.exe', 'node.exe', 'cmd.exe') -and
    (
        ($_.ExecutablePath -and $_.ExecutablePath.StartsWith($Root, [System.StringComparison]::OrdinalIgnoreCase)) -or
        ($_.ExecutablePath -and $_.ExecutablePath -like '*\TickStockPanelVenv\Scripts\python.exe') -or
        ($_.CommandLine -and $_.CommandLine.IndexOf($Root, [System.StringComparison]::OrdinalIgnoreCase) -ge 0)
    ) -and
    (
        ($_.CommandLine -and $_.CommandLine -like '*uvicorn*app.main:app*') -or
        ($_.CommandLine -and $_.CommandLine -like '*vite*--port*3011*') -or
        ($_.ExecutablePath -and $_.ExecutablePath -like '*\tick-stock-panel\backend\.venv\Scripts\python.exe')
    )
} | ForEach-Object { Add-Target ([int]$_.ProcessId) }

$ids = @($targets)
foreach ($processId in $ids) {
    $null = & cmd /c "taskkill /F /T /PID $processId 2>nul"
}
Remove-Item (Join-Path $Root '.tsp-pids') -Force -ErrorAction SilentlyContinue

Start-Sleep -Seconds 1
$still = @($ports | Where-Object { Get-NetTCPConnection -LocalPort $_ -State Listen -ErrorAction SilentlyContinue })
if (-not $Quiet) {
    if ($still.Count) {
        Write-Host "仍有端口占用：$($still -join ', ')。请手动检查 Get-NetTCPConnection -LocalPort 3018,3011" -ForegroundColor Yellow
        exit 1
    } elseif ($ids.Count) {
        Write-Host "TSP 已停止（PID: $($ids -join ', ')）"
    } else {
        Write-Host "TSP 当前未运行"
    }
}
exit 0
