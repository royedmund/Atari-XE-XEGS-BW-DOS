param([string]$FatFsPath="D:/Downloads/pico_fatfs",[string]$BuildDir="build-pc-048",[int]$Patch=8,[int]$Minor=4,[switch]$WindowsExe,[switch]$ExperimentalHDWrite,[switch]$RollbackTest,[switch]$Terminal,[switch]$RawSysEx,[switch]$GaiaStudio)
$ErrorActionPreference="Stop"
Set-Location (Join-Path $PSScriptRoot "../..")
function Run([string]$Program,[string[]]$Arguments) {
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program failed ($LASTEXITCODE)" }
}
if ($Minor -lt 4 -or $Minor -gt 255 -or $Patch -lt 0 -or $Patch -gt 255 -or ($Minor -eq 4 -and $Patch -lt 8)) { throw "Choose a new version >=0.4.8" }
Run python @("PICO/tests/test_check_midi.py")
Run python @("PICO/tests/test_pc_upload.py")
Run python @("PICO/tests/test_pc_download.py")
Run python @("PICO/tests/test_bwdos_read.py")
Run python @("PICO/tests/test_bwdos_write.py")
Run python @("PICO/tests/test_hd_patch.py")
Run python @("PICO/tests/test_hd_stage.py")
Run python @("PICO/atari/bwtools/transfer/test_transfer.py")
Run python @("PICO/atari/bwtools/transfer/build_transfer.py","$BuildDir/ATARI")
Run python @("PICO/atari/bwtools/pcserial/build_pcstat.py","$BuildDir/ATARI/PCSTAT.XEX")
Run python @("PICO/atari/bwtools/reboot/build_reboot.py","$BuildDir/ATARI/REBOOT.XEX")
Run python @("PICO/atari/bwtools/pcserial/build_pcsync.py","$BuildDir/ATARI/PCSYNC.XEX")
Run python @("PICO/tests/test_pc_sync.py")
Run python @("PICO/tests/test_pc_recovery.py")
Run python @("PICO/tests/test_pc_rollback.py")
Run python @("PICO/tests/test_pc_terminal.py")
Run python @("PICO/atari/bwtools/pcserial/build_pcterm.py","$BuildDir/ATARI/PCTERM.XEX")
Run python @("PICO/tests/test_picoupd.py")
Run python @("PICO/tools/build_picoupd.py","$BuildDir/ATARI/PICOUPD.XEX")
Run cmake @("-S","PICO/firmware","-B",$BuildDir,"-G","Ninja","-DPICO_BOARD=pico2","-DPICO_FATFS_PATH=$FatFsPath","-DATARI_BUILD_UPDATER=ON","-DATARI_UPDATE_FLASH=ON","-DATARI_UPDATE_TBYB=ON","-DATARI_DISK_WRITE=ON","-DATARI_SD_PLAYER=ON","-DATARI_SMF_RAW_SYSEX=$([int]$RawSysEx.IsPresent)","-DATARI_TRACKER=ON","-DATARI_FOUR_DRIVES=ON","-DATARI_PICOHD=ON","-DATARI_MIDIMON=ON","-DATARI_GAIA_STUDIO=$([int]$GaiaStudio.IsPresent)","-DATARI_FILE_TRANSFER=ON","-DATARI_PC_SERIAL=ON","-DATARI_HD_EXPERIMENTAL_WRITE=$([int]$ExperimentalHDWrite.IsPresent)","-DATARI_HD_ROLLBACK_TEST=$([int]$RollbackTest.IsPresent)","-DATARI_PC_TERMINAL=$([int]$Terminal.IsPresent)","-DATARI_FW_MAJOR=0","-DATARI_FW_MINOR=$Minor","-DATARI_FW_PATCH=$Patch")
Run cmake @("--build",$BuildDir,"--target","atari_sio_updater")
Run python @("PICO/tools/package_update.py","$BuildDir/atari_sio_updater.bin","$BuildDir/UPDATE/ATARISIO.UPD")
if ($WindowsExe) {
    Run python @("-m","PyInstaller","--noconfirm","--onefile","--windowed","--name","PicoSIOManager","--distpath","$BuildDir/WINDOWS","--workpath","$BuildDir/pyinstaller","--specpath",$BuildDir,"PICO/tools/pc_manager.py")
    Run python @("-m","PyInstaller","--noconfirm","--onefile","--windowed","--name","PicoSIOFileManager","--distpath","$BuildDir/WINDOWS","--workpath","$BuildDir/pyinstaller","--specpath",$BuildDir,"PICO/tools/pc_fileman.py")
}
Get-FileHash "$BuildDir/UPDATE/ATARISIO.UPD" -Algorithm SHA256
