# =====================================================================
#  岗位调研台 JobScope · 启动本地看板
#  用法：
#    .\scripts\web.ps1                  # http://127.0.0.1:8788，自动打开浏览器
#    .\scripts\web.ps1 -Port 8790       # 换端口
#    .\scripts\web.ps1 -NoBrowser       # 不自动打开浏览器
# =====================================================================
param(
    [int]$Port = 8788,
    [switch]$NoBrowser
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$utf8 = New-Object System.Text.UTF8Encoding $false
try { [Console]::OutputEncoding = $utf8 } catch { }
try { $null = & chcp 65001 2>$null } catch { }

$VenvPy = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPy)) {
    Write-Host "还没安装。请先运行： .\scripts\install.ps1" -ForegroundColor Red
    exit 1
}
$inUse = $false
try {
    if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) { $inUse = $true }
} catch { }
if ($inUse) {
    Write-Host ""
    Write-Host "  端口 $Port 已被占用。可能看板已在运行，直接打开：" -ForegroundColor Yellow
    Write-Host "     http://127.0.0.1:$Port" -ForegroundColor Cyan
    Write-Host "  想换端口： .\scripts\web.ps1 -Port 8790" -ForegroundColor Gray
    Write-Host ""
    exit 1
}

$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"
$env:PYTHONPATH = Join-Path $Root "src"
$argv = @("-m", "job_scope", "serve", "--port", "$Port")
if ($NoBrowser) { $argv += "--no-open" }

Write-Host ""
Write-Host "  正在启动岗位调研台…" -ForegroundColor Green
Write-Host "  浏览器会自动打开；若没有，请访问：" -ForegroundColor Gray
Write-Host "     http://127.0.0.1:$Port" -ForegroundColor Cyan
Write-Host "  停止服务：按 Ctrl + C" -ForegroundColor Gray
Write-Host ""
& $VenvPy @argv
exit $LASTEXITCODE

