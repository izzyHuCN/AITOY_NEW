param(
  [string]$IdfRoot='C:\Espressif\frameworks\esp-idf-v6.1',
  [string]$Python='C:\Espressif\python_env\idf6.1_py3.11_env\Scripts\python.exe',
  [string]$CompilerBin='C:\Espressif\tools\xtensa-esp-elf\esp-15.2.0_20251204\xtensa-esp-elf\bin',
  [string]$CMake='C:\Espressif\tools\cmake\3.30.2\bin\cmake.exe',
  [string]$Ninja='C:\Espressif\tools\ninja\1.12.1\ninja.exe'
)
$ErrorActionPreference='Stop'
$projectRoot=Split-Path -Parent $PSScriptRoot
foreach ($p in @($IdfRoot,$Python,$CompilerBin,$CMake,$Ninja)) { if (!(Test-Path -LiteralPath $p)) { throw "工具不存在: $p" } }
$env:PROCESSOR_ARCHITECTURE='AMD64'
$env:IDF_SKIP_CHECK_SUBMODULES='1'
$env:IDF_PATH=$IdfRoot
$env:IDF_TOOLS_PATH='C:\Espressif'
$env:IDF_PYTHON_ENV_PATH=Split-Path -Parent (Split-Path -Parent $Python)
$env:PATH=(Split-Path -Parent $Python)+';'+$CompilerBin+';'+(Split-Path -Parent $CMake)+';'+(Split-Path -Parent $Ninja)+';'+$env:PATH
New-Item -ItemType Directory -Path "$projectRoot\state" -Force | Out-Null
& $CMake -G Ninja -DPYTHON_DEPS_CHECKED=1 "-DPYTHON=$Python" -DESP_PLATFORM=1 -DCCACHE_ENABLE=0 -B "$projectRoot\build\firmware" -S "$projectRoot\firmware" *> "$projectRoot\state\firmware-build.log"
if ($LASTEXITCODE) { throw '固件CMake配置失败，查看state/firmware-build.log' }
& $Ninja -C "$projectRoot\build\firmware" -j4 *>> "$projectRoot\state\firmware-build.log"
if ($LASTEXITCODE) { Get-Content "$projectRoot\state\firmware-build.log" -Tail 20; throw '固件编译失败' }
Get-Content "$projectRoot\state\firmware-build.log" -Tail 8
Write-Output '仅完成编译；本脚本不打开串口、不包含烧录步骤。'
