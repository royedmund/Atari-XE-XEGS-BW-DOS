param([string]$BaseImage, [string]$FirmwareKit)
$ErrorActionPreference = 'Stop'
$root = 'D:\downloads\Atari-XE-XEGS-BW-DOS'
if ($PSScriptRoot -ne $root) { throw "Run from $root" }
Set-Location -LiteralPath $root
$dev = 'D:\downloads\PicoBuild\2W'
$work = Join-Path $dev (Get-Date -Format 'yyyyMMdd-HHmmss-fff')
if (Test-Path $work) { throw 'Build already exists' }
foreach ($dir in 'temp','cache','home','deps') {
    New-Item -ItemType Directory -Force -Path "$work\$dir" | Out-Null
}
$pico = Join-Path $env:USERPROFILE '.pico-sdk'
foreach ($pattern in 'toolchain\*\bin','cmake\*\bin','ninja\*','picotool\*\picotool','picotool\*') {
    Get-ChildItem "$pico\$pattern" -Directory -ErrorAction SilentlyContinue | Sort-Object FullName -Descending | ForEach-Object { $env:Path += ";$($_.FullName)" }
}
foreach ($name in 'TEMP','TMP','TMPDIR') { Set-Item "Env:$name" "$work\temp" }
foreach ($name in 'PIP_CACHE_DIR','XDG_CACHE_HOME','PICO_SDK_CACHE_DIR','CCACHE_DIR','PYINSTALLER_CONFIG_DIR') { Set-Item "Env:$name" "$work\cache" }
foreach ($name in 'HOME','XDG_CONFIG_HOME','XDG_DATA_HOME','APPDATA','LOCALAPPDATA') { Set-Item "Env:$name" "$work\home" }
foreach ($name in 'PICO_SDK_PATH','PICO_FATFS_PATH','PICO_TINYUSB_PATH','PICO_EXTRAS_PATH','PICO_SDK_FETCH_FROM_GIT','GIT_DIR','GIT_WORK_TREE','GIT_INDEX_FILE') { Remove-Item "Env:$name" -ErrorAction SilentlyContinue }
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONNOUSERSITE = '1'
$env:PYTHONPATH = "$work\deps"
$env:PYTHONUTF8 = '1'
$env:PIP_DISABLE_PIP_VERSION_CHECK = '1'
$env:GIT_CONFIG_COUNT = '1'
$env:GIT_CONFIG_KEY_0 = 'core.longpaths'
$env:GIT_CONFIG_VALUE_0 = 'true'
function Invoke-BuildPython {
    & python -B @args
    if ($LASTEXITCODE -ne 0) { throw "Python failed ($LASTEXITCODE) $args" }
}
$required = @('python','node','git')
if (!$FirmwareKit) { $required += 'cmake','ninja','arm-none-eabi-gcc','arm-none-eabi-g++' }
foreach ($tool in $required) { Get-Command $tool -ErrorAction Stop | Out-Null }
Invoke-BuildPython -m pip install --target "$work\deps" py65==1.2.0 pyserial pyinstaller
foreach ($test in 'pc_sync','pc_upload','pc_download','wifi','picoupd','picohd_v003','rebuild_picohd') {
    Invoke-BuildPython "PICO/tests/test_$test.py"
}
$buildArgs = @('rebuild_2w.py',"$work\release")
if (!$BaseImage -and (Test-Path 'D:\downloads\PICOHD.IMG' -PathType Leaf)) { $BaseImage = 'D:\downloads\PICOHD.IMG' }
if ($BaseImage) { $buildArgs += '--base',$BaseImage } else { Write-Warning 'Building a clean image. Keep your working image separate.' }
if ($FirmwareKit) { $buildArgs += '--firmware',$FirmwareKit }
Invoke-BuildPython @buildArgs
$win = "$work\release\Windows"
foreach ($app in 'PICOHD-File-Manager','PicoSIO-WiFi') {
    $src = if ($app -eq 'PICOHD-File-Manager') { 'picohd_windows' } else { 'pc_fileman' }
    Invoke-BuildPython -m PyInstaller --onefile --windowed --name $app --distpath $win --workpath "$work\pyi" --specpath $work "$root\PICO\tools\$src.py"
}
Get-ChildItem $win -Filter *.exe | ForEach-Object { (Get-FileHash $_.FullName).Hash.ToLower() + '  Windows/' + $_.Name } | Add-Content "$work\release\SHA256SUMS.txt" -Encoding ASCII
Write-Host "PASS Pico 2 W release at $work\release"
