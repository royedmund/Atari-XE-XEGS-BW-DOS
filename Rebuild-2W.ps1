param([string]$BaseImage, [string]$FirmwareKit, [switch]$PathImage, [switch]$ImageOnly, [switch]$FromScratch)
$ErrorActionPreference = 'Stop'
$root = 'D:\downloads\Atari-XE-XEGS-BW-DOS'
$windowsHost = $env:OS -eq 'Windows_NT'
if ($FromScratch -and ($BaseImage -or $FirmwareKit)) {
    throw 'FromScratch does not accept a base image or firmware kit.'
}
if ($windowsHost) {
    if ($FromScratch -and $PSScriptRoot.StartsWith('D:\downloads\',[StringComparison]::OrdinalIgnoreCase)) {
        $root = $PSScriptRoot
    }
    if ($PSScriptRoot -ne $root) { throw "Run from $root" }
    $dev = 'D:\downloads\PicoBuild\2W'
    if (!$FromScratch -and !$BaseImage -and $PathImage -and (Test-Path -LiteralPath 'D:\downloads\PICOHD(1).zip' -PathType Leaf)) {
        $BaseImage = 'D:\downloads\PICOHD(1).zip'
    }
    if (!$FromScratch -and !$BaseImage -and (Test-Path -LiteralPath 'D:\downloads\PICOHD.IMG' -PathType Leaf)) {
        $BaseImage = 'D:\downloads\PICOHD.IMG'
    }
} else {
    if (!$ImageOnly) { throw 'The complete Windows release requires Windows.' }
    $root = $PSScriptRoot
    $dev = Join-Path $root 'build/2W'
}
Set-Location -LiteralPath $root
if ($ImageOnly -and $FirmwareKit) { throw 'Omit FirmwareKit for the image build.' }
if (!$FromScratch -and $PathImage -and !$BaseImage) { throw 'Supply -BaseImage with your offline PICOHD.IMG or PICOHD(1).zip under D:\downloads.' }
if ($BaseImage) {
    $BaseImage = (Resolve-Path -LiteralPath $BaseImage).Path
    Write-Host "Using offline backup $BaseImage"
}
$work = Join-Path $dev (Get-Date -Format 'yyyyMMdd-HHmmss-fff')
if (Test-Path $work) { throw 'Build already exists' }
foreach ($dir in 'temp','cache','home','deps') {
    New-Item -ItemType Directory -Force -Path "$work/$dir" | Out-Null
}
if ($windowsHost -and !$ImageOnly) {
    $pico = Join-Path $env:USERPROFILE '.pico-sdk'
    foreach ($pattern in 'toolchain\*\bin','cmake\*\bin','ninja\*','picotool\*\picotool','picotool\*') {
        Get-ChildItem "$pico\$pattern" -Directory -ErrorAction SilentlyContinue | Sort-Object FullName -Descending | ForEach-Object { $env:Path += ";$($_.FullName)" }
    }
}
foreach ($name in 'TEMP','TMP','TMPDIR') { Set-Item "Env:$name" "$work/temp" }
foreach ($name in 'PIP_CACHE_DIR','XDG_CACHE_HOME','PICO_SDK_CACHE_DIR','CCACHE_DIR','PYINSTALLER_CONFIG_DIR') { Set-Item "Env:$name" "$work/cache" }
foreach ($name in 'HOME','XDG_CONFIG_HOME','XDG_DATA_HOME','APPDATA','LOCALAPPDATA') { Set-Item "Env:$name" "$work/home" }
foreach ($name in 'PICO_SDK_PATH','PICO_FATFS_PATH','PICO_TINYUSB_PATH','PICO_EXTRAS_PATH','PICO_SDK_FETCH_FROM_GIT','GIT_DIR','GIT_WORK_TREE','GIT_INDEX_FILE') { Remove-Item "Env:$name" -ErrorAction SilentlyContinue }
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONNOUSERSITE = '1'
$env:PYTHONPATH = "$work/deps"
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

foreach ($tool in $required) { Get-Command $tool -ErrorAction Stop | Out-Null }
$packages = @('py65==1.2.0','pyserial')
if (!$ImageOnly) { $packages += 'pyinstaller' }
Invoke-BuildPython -m pip install --target "$work/deps" @packages
foreach ($test in 'pc_sync','pc_upload','pc_download','wifi','wifisync','telnet80','picoupd','picohd_v003','rebuild_picohd') {
    Invoke-BuildPython "PICO/tests/test_$test.py"
}
$buildArgs = @('rebuild_2w.py',"$work/release")
if ($BaseImage) { $buildArgs += '--base',$BaseImage } else { Write-Warning 'Building a clean image. Keep your working image separate.' }
if ($FirmwareKit) { $buildArgs += '--firmware',$FirmwareKit }
if ($FromScratch) { $buildArgs += '--from-scratch' }
if ($PathImage) { $buildArgs += '--path-image' }
if ($ImageOnly) { $buildArgs += '--image-only' }
Invoke-BuildPython @buildArgs
Write-Host "Image $(Join-Path $work 'release/SD/PICOHD.IMG')"
if ($ImageOnly) { return }
$win = "$work\release\Windows"
foreach ($app in 'PICOHD-File-Manager','PicoSIO-WiFi') {
    $src = if ($app -eq 'PICOHD-File-Manager') { 'picohd_windows' } else { 'wifi_fileman' }
    $extra = @()
    if ($app -eq 'PicoSIO-WiFi') { $extra = @('--exclude-module','serial','--runtime-tmpdir','D:\downloads') }
    Invoke-BuildPython -m PyInstaller --onefile --windowed @extra --name $app --distpath $win --workpath "$work\pyi" --specpath $work "$root\PICO\tools\$src.py"
}
Get-ChildItem $win -Filter *.exe | ForEach-Object { (Get-FileHash $_.FullName).Hash.ToLower() + '  Windows/' + $_.Name } | Add-Content "$work\release\SHA256SUMS.txt" -Encoding ASCII
Write-Host "PASS Pico 2 W release at $work/release"
