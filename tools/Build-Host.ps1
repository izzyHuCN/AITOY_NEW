param(
  [string]$CMake = 'C:\Espressif\tools\cmake\3.30.2\bin\cmake.exe',
  [string]$Ninja = 'C:\Espressif\tools\ninja\1.12.1\ninja.exe',
  [string]$VsVars = 'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat'
)
$ErrorActionPreference='Stop'
$projectRoot=Split-Path -Parent $PSScriptRoot
foreach ($toolPath in @($CMake,$Ninja,$VsVars)) { if (!(Test-Path -LiteralPath $toolPath)) { throw "工具不存在: $toolPath" } }
New-Item -ItemType Directory -Path "$projectRoot\state" -Force | Out-Null
$command='call "'+$VsVars+'" >nul && "'+$CMake+'" -S "'+$projectRoot+'" -B "'+$projectRoot+'\build\host" -G Ninja -DCMAKE_MAKE_PROGRAM="'+$Ninja+'" -DCMAKE_BUILD_TYPE=Release && "'+$CMake+'" --build "'+$projectRoot+'\build\host"'
& cmd.exe /d /c $command *> "$projectRoot\state\host-build.log"
if ($LASTEXITCODE) { Get-Content "$projectRoot\state\host-build.log" -Tail 20; throw 'C++构建失败' }
Get-Content "$projectRoot\state\host-build.log" -Tail 5
