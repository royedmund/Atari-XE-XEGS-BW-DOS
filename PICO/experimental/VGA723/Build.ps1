$ErrorActionPreference = 'Stop'
$pico = Join-Path $env:USERPROFILE '.pico-sdk'
foreach ($pattern in 'toolchain\*\bin','cmake\*\bin','ninja\*','picotool\*\picotool','picotool\*') {
    Get-ChildItem "$pico\$pattern" -Directory -ErrorAction SilentlyContinue | Sort-Object FullName -Descending | Select-Object -First 1 | ForEach-Object { $env:Path = $_.FullName + ';' + $env:Path }
}
foreach ($name in 'PICO_SDK_PATH','PICO_FATFS_PATH','PICO_TINYUSB_PATH','PICO_EXTRAS_PATH','GIT_DIR','GIT_WORK_TREE','GIT_INDEX_FILE') {
    Remove-Item "Env:$name" -ErrorAction SilentlyContinue
}
foreach ($cmd in 'git','cmake','ninja','arm-none-eabi-gcc','python') { Get-Command $cmd -ErrorAction Stop | Out-Null }
$work = Join-Path 'D:\downloads\PicoBuild\VGA723' (Get-Date -Format 'yyyyMMdd-HHmmss-fff')
New-Item -ItemType Directory -Path $work | Out-Null
$env:TEMP=$work
$env:TMP=$work
python "$PSScriptRoot\build.py" $work
if ($LASTEXITCODE -ne 0) { throw 'Test build failed. Do not install partial files.' }
Get-FileHash "$work\release\*" -Algorithm SHA256 | Format-List
Write-Host "PASS - 0.7.23 Pico 2 W test build - $work\release"
