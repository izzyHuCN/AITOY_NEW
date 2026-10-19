param([string]$Python='C:\Espressif\python_env\idf5.5_py3.11_env\Scripts\python.exe')
$ErrorActionPreference='Stop'
$projectRoot=Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$env:PYTHONIOENCODING='utf-8'
if (!(Test-Path -LiteralPath 'build\host\voice_gate_check.exe')) { throw 'Build-Host.ps1 required for voice gate checks.' }
& .\build\host\voice_gate_check.exe
if ($LASTEXITCODE) { throw 'Voice gate checks failed' }
if (!(Test-Path -LiteralPath 'build\host\matcher_cli.exe')) { throw '请先运行 tools\Build-Host.ps1，避免跳过C++一致性测试。' }
& $Python -m unittest discover -s tests -t . -v
if ($LASTEXITCODE) { throw '测试失败' }
& $Python tools\evaluate.py
if ($LASTEXITCODE) { throw '样例评估失败' }
