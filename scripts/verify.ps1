# 岗位调研台 · 运行单元测试（不访问外部网络）
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"
$env:PYTHONPATH = Join-Path $Root "src"
& (Join-Path $Root ".venv\Scripts\python.exe") -m unittest discover -s tests -v
exit $LASTEXITCODE

