$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$compiler = @((Get-Command ISCC.exe -ErrorAction Ignore).Source, "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe") | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
if (!$compiler) {throw 'Install Inno Setup 6 first'}
python -m PyInstaller --noconfirm --distpath payload --log-level WARN picker.spec
if ($LASTEXITCODE) {throw 'PyInstaller failed'}
python notices.py
if ($LASTEXITCODE) {throw 'License collection failed'}
& $compiler /Q setup.iss
if ($LASTEXITCODE) {throw 'Inno Setup failed'}
Get-FileHash dist\*Setup.exe
