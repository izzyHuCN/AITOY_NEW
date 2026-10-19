$ErrorActionPreference='Stop'
$projectRoot=Split-Path -Parent $PSScriptRoot
$python='C:\Espressif\python_env\idf5.5_py3.11_env\Scripts\python.exe'
$compiler='C:\Espressif\tools\xtensa-esp-elf\esp-14.2.0_20260121\xtensa-esp-elf\bin'
$cmake='C:\Espressif\tools\cmake\3.30.2\bin\cmake.exe'
$ninja='C:\Espressif\tools\ninja\1.12.1\ninja.exe'
$env:IDF_PATH='C:\AITOY\esp-idf-5.5'
$env:IDF_TOOLS_PATH='C:\Espressif'
$env:IDF_PYTHON_ENV_PATH=Split-Path -Parent (Split-Path -Parent $python)
$env:IDF_SKIP_CHECK_SUBMODULES='1'
$env:IDF_COMPONENT_MANAGER='0'
$env:PROCESSOR_ARCHITECTURE='AMD64'
$env:PYTHONIOENCODING='utf-8'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PATH=(Split-Path -Parent $python)+';'+$compiler+';'+(Split-Path -Parent $cmake)+';'+(Split-Path -Parent $ninja)+';'+$env:PATH
foreach($tool in @($python,$compiler,$cmake,$ninja,$env:IDF_PATH)){if(!(Test-Path -LiteralPath $tool)){throw "Missing build tool: $tool"}}
New-Item -ItemType Directory -Path "$projectRoot\state" -Force | Out-Null
# Merge the native stderr stream explicitly: with ErrorActionPreference=Stop, "*>" keeps
# child stderr as an error record and aborts the build on an IDF informational warning.
# Windows PowerShell 5.1 turns a child process's stderr into an error record even when
# merged with 2>&1, which ErrorActionPreference=Stop would escalate into a build abort.
$nativePreference=$ErrorActionPreference
$ErrorActionPreference='Continue'
& $cmake -G Ninja -DPYTHON_DEPS_CHECKED=1 "-DPYTHON=$python" -DESP_PLATFORM=1 -DCCACHE_ENABLE=0 "-DSDKCONFIG=$projectRoot/state/sdkconfig-speech" -B "$projectRoot/build/speech" -S "$projectRoot/firmware-speech" 2>&1 | Tee-Object -FilePath "$projectRoot/state/speech-build.log"
$cmake_rc=$LASTEXITCODE
& $ninja -C "$projectRoot/build/speech" -j4 2>&1 | Tee-Object -FilePath "$projectRoot/state/speech-build.log" -Append
$ninja_rc=$LASTEXITCODE
$ErrorActionPreference=$nativePreference
if($cmake_rc){Get-Content "$projectRoot/state/speech-build.log" -Tail 20;throw 'Speech CMake failed'}
if($ninja_rc){Get-Content "$projectRoot/state/speech-build.log" -Tail 20;throw 'Speech build failed'}
Get-Content "$projectRoot/state/speech-build.log" -Tail 8
Write-Output 'Build only. No serial access or flashing.'
