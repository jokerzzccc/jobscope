# =====================================================================
#  岗位调研台 JobScope · 一键安装
#  用法：powershell -ExecutionPolicy Bypass -File scripts\install.ps1
# =====================================================================
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  岗位调研台 JobScope · 安装程序" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

Write-Host "[1/3] 检查 Python (需要 3.11 或更高) ..." -ForegroundColor Yellow
$PyExe = $null
foreach ($cand in @("python", "py")) {
    try {
        $ver = & $cand -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
        if ($LASTEXITCODE -eq 0 -and $ver) {
            $parts = "$ver".Trim().Split(".")
            if ([int]$parts[0] -eq 3 -and [int]$parts[1] -ge 11) {
                $PyExe = $cand
                Write-Host "  ✓ Python $ver ($cand)" -ForegroundColor Green
                break
            }
        }
    } catch { }
}
if (-not $PyExe) {
    Write-Host "  ✗ 没找到 Python 3.11+。请先安装 https://www.python.org/downloads/ ，安装时勾选 Add python.exe to PATH。" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "[2/3] 创建虚拟环境并安装依赖（requests / openpyxl / cryptography）..." -ForegroundColor Yellow
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    & $PyExe -m venv .venv
    if ($LASTEXITCODE -ne 0) { Write-Host "  ✗ 创建 .venv 失败" -ForegroundColor Red; exit 1 }
    Write-Host "  ✓ 已创建 .venv" -ForegroundColor Green
} else {
    Write-Host "  · .venv 已存在，跳过创建" -ForegroundColor Gray
}
$VenvPy = Join-Path $Root ".venv\Scripts\python.exe"
& $VenvPy -m pip install --disable-pip-version-check -q -r requirements.txt
if ($LASTEXITCODE -ne 0) { Write-Host "  ✗ 依赖安装失败，请检查网络或 Pip 源。" -ForegroundColor Red; exit 1 }
Write-Host "  ✓ Python 依赖已安装" -ForegroundColor Green

Write-Host ""
Write-Host "[3/3] 创建数据与输出目录 ..." -ForegroundColor Yellow
foreach ($d in @("data", "output", "output\reports", "output\data")) {
    if (-not (Test-Path $d)) { New-Item -ItemType Directory -Path $d -Force | Out-Null }
}
Write-Host "  ✓ 就绪" -ForegroundColor Green

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  安装完成！" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "下一步：" -ForegroundColor Yellow
Write-Host "  .\scripts\web.ps1                    # 启动本地看板（http://127.0.0.1:8788）" -ForegroundColor Cyan
Write-Host "  .\scripts\run.ps1 projects           # 列出调研项目" -ForegroundColor Gray
Write-Host "  .\scripts\run.ps1 import <求职舱导出的.json> --keyword 软件开发 --city 成都" -ForegroundColor Gray
Write-Host ""
Write-Host "提示：BOSS 岗位由开源项目「求职舱」采集并导出，本项目不会登录或抓取 BOSS。" -ForegroundColor Gray
Write-Host ""

