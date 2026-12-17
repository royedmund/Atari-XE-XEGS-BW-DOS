# Windows GAIA build / test / optional firmware compilation & committed Git sync.
[CmdletBinding()]
param(
    [switch]$Suite,
    [switch]$Firmware,
    [switch]$Sync,
    [string]$Python = 'python',
    [string]$FatFsPath = $env:PICO_FATFS_PATH,
    [string]$SdkPath = $env:PICO_SDK_PATH
)
$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
function Invoke-Checked([string]$Program, [string[]]$Arguments) {
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program failed (exit $LASTEXITCODE)" }
}
Push-Location $Root
try {
    if ($Sync) {
        $Branch = & git branch --show-current
        if ($LASTEXITCODE -ne 0 -or $Branch -cnotin @('main','gaia-studio-v01')) { throw 'Sync requires main or gaia-studio-v01.' }
        $Changes = & git status --porcelain
        if ($LASTEXITCODE -ne 0 -or $Changes) { throw 'Commit or stash local changes before synchronising; no automatic commit or overwrite.' }
        Invoke-Checked 'git' @('pull','--ff-only','origin',$Branch)
    }
    $XexOut = Join-Path $Root 'build-gaia-xex'
    $Builder = 'PICO/tools/build_gaia.py'
    if ($Suite) {
        $Builder = 'PICO/tools/build_pico_suite.py'
        $XexOut = Join-Path $XexOut 'suite'
    }
    Invoke-Checked $Python @($Builder,'--output',$XexOut)
    if ($Firmware) {
        if (-not $SdkPath -or -not (Test-Path (Join-Path $SdkPath 'external/pico_sdk_import.cmake'))) { throw 'Set PICO_SDK_PATH to the installed Pico SDK 2.3.0.' }
        if (-not $FatFsPath -or -not (Test-Path (Join-Path $FatFsPath 'CMakeLists.txt'))) { throw 'Set PICO_FATFS_PATH to the pinned pico_fatfs checkout.' }
        $env:PICO_SDK_PATH = (Resolve-Path $SdkPath).Path
        $FatFsPath = (Resolve-Path $FatFsPath).Path
        $BuildDir = Join-Path $Root 'build-gaia'
        $Flags = @(
            '-DPICO_BOARD=pico2_w', "-DPICO_FATFS_PATH=$FatFsPath",
            '-DATARI_BUILD_UPDATER=ON','-DATARI_UPDATE_FLASH=ON','-DATARI_UPDATE_TBYB=ON',
            '-DATARI_DISK_WRITE=ON','-DATARI_SD_PLAYER=ON','-DATARI_TRACKER=ON',
            '-DATARI_FOUR_DRIVES=ON','-DATARI_PICOHD=ON','-DATARI_MIDIMON=ON',
            '-DATARI_GAIA_STUDIO=ON','-DATARI_FILE_TRANSFER=ON',
            '-DATARI_FW_MAJOR=0','-DATARI_FW_MINOR=7','-DATARI_FW_PATCH=11',
            '-DATARI_HD_EXPERIMENTAL_WRITE=ON','-DATARI_HD_ROLLBACK_TEST=OFF',
           '-DATARI_SMF_RAW_SYSEX=OFF'
        )
        Invoke-Checked 'cmake' (@('-S','PICO/firmware','-B',$BuildDir,'-G','Ninja') + $Flags)
        Invoke-Checked 'cmake' @('--build',$BuildDir,'--target','atari_sio_updater')
        $Package = Join-Path $BuildDir 'GAIA-UPDATE/ATARISIO.UPD'
        New-Item -ItemType Directory -Force (Split-Path $Package) | Out-Null
        Invoke-Checked $Python @('PICO/tools/package_wifi.py',(Join-Path $BuildDir 'atari_sio_updater.bin'),$Package)
        Get-FileHash -Algorithm SHA256 $Package
        Write-Warning 'Experimental 0.7.11 package: no automatic flashing; only install if firmware is older and hardware rollback is available.'
    }
    if ($Sync) {
        Invoke-Checked 'git' @('push','origin',$Branch)
    }
    Write-Host "Native Atari XEX files: $XexOut"
} finally {
    Pop-Location
}
