# =====================================================================
#  岗位调研台 JobScope · 命令行
#  用法：
#    .\scripts\run.ps1 projects
#    .\scripts\run.ps1 import "<求职舱导出的.json>" --keyword 软件开发 --city 成都
#    .\scripts\run.ps1 refresh-official
#    .\scripts\run.ps1 export
# =====================================================================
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
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"
$env:PYTHONPATH = Join-Path $Root "src"
& $VenvPy -m job_scope @args
exit $LASTEXITCODE

