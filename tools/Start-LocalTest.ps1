$ErrorActionPreference='Stop'
$projectRoot=Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$candidates=@('C:\Users\26922\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe','C:\Espressif\python_env\idf5.5_py3.11_env\Scripts\python.exe','C:\Espressif\python_env\idf6.1_py3.11_env\Scripts\python.exe')
$selected=$null
foreach($candidate in $candidates){
    if(Test-Path -LiteralPath $candidate){
        & $candidate -c 'import tkinter, cryptography' 2>$null
        if($LASTEXITCODE -eq 0){$selected=$candidate;break}
    }
}
if(-not $selected){throw 'No Python with tkinter and cryptography found. See TESTING.md.'}
$env:PYTHONIOENCODING='utf-8'
& $selected (Join-Path $projectRoot 'tools\test_rabbit.py')
if($LASTEXITCODE){throw 'Local test failed. See TESTING.md.'}
