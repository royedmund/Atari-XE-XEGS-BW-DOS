# PICOHD v004 for BW-DOS 1.5

This experimental image adds a resident search path for standalone commands on the standard XBW15.DOS supplied with the project. The boot file is D1:>STARTUP.BAT. It contains five ATASCII records.

```text
MAN HELP
PATH.SYS D1:>DOS;D2:>TOOLS;D2:>MUSIC;D2:>COMMS
CLOCK.SYS ON
TIMESYNC
DARK
```

PATH.SYS lives in D1:>DOS. It checks the kernel signature and hooks the external command dispatcher in RAM at $0D9B. It reserves two pages plus alignment below the new MEMLO and chains DOSINI. The driver tries the listed folders in order with read-only opens. It leaves internal commands, explicit paths, drive-qualified commands and batch invocation to BW-DOS. A miss falls back to normal DOS lookup. Only single-level D1–D9 directory names of one to eight uppercase letters or digits are supported. Keep the entire line within 64 characters. Cold boot to reload a changed list.

CLOCK.SYS provides the software clock. TIMESYNC requests the Pico clock once at startup. Allow about 30 seconds if the network is unavailable. A Wi-Fi failure does not require a firmware update to boot. With firmware 0.7.2 use TIMEZONE=Australia/Sydney in the existing SD root WIFI.CFG. DARK applies soft white on black. Run DARK again for blue.

## Installation and recovery

Keep a complete offline backup. The image replaces all four virtual drives. It does not merge files from a card. Compare the intended base with your own backup before installation. With the Atari and Pico off, use a PC card reader to replace only PICOHD.IMG at the card root. Keep WIFI.CFG, MIDI, TUTOR and the remaining SD files. Safely eject and cold boot. No firmware files are included.

At the D1 prompt try JUKEBOX, IPCONFIG and DARK. If the path is unavailable, try explicit paths such as D2:>TOOLS>DARK. To roll back, power off and restore the original PICOHD.IMG from the offline backup.

## From scratch with GitHub sources

Use a new directory below D:\downloads for each clone. This command keeps your existing checkout and all offline backups untouched. Requires Git, Python, Node, CMake, Ninja, an Arm embedded toolchain and picotool.

```powershell
$d="D:\downloads\XE-$(Get-Date -Format yyyyMMdd-HHmmss)"; git clone -c core.autocrlf=false --depth 1 --branch main https://github.com/royedmund/Atari-XE-XEGS-BW-DOS.git $d; if ($?) { powershell -NoProfile -ExecutionPolicy Bypass -File "$d\Rebuild-2W.ps1" -FromScratch -PathImage }
```

- `-FromScratch` disables automatic detection of previous images and firmware kits. All partitions come from the BW-DOS 1.5 ATR masters in DISKS/upstream. Personal files and legacy programs from previous images are absent.
- `-PathImage` builds the five-line startup in release\SD\PICOHD.IMG and a separate release\Minimal\PICOHD.IMG with the original MAN HELP startup. Both use the same freshly built D2 applications. Test one at a time.
- Add `-ImageOnly` for Atari programs and disks without Windows or Pico builds.

Outputs go into a new timestamped folder under D:\downloads\PicoBuild\2W. Nothing is installed on the card or flashed automatically.

## Rebuild from your own backup

Run from D:\downloads\Atari-XE-XEGS-BW-DOS with Git, Python, Node, CMake, Ninja, the Arm embedded toolchain and picotool installed. Keep the offline backup under D:\downloads. With -PathImage the script looks for PICOHD(1).zip first and then PICOHD.IMG. To select a different backup use -BaseImage with its quoted full path. The ZIP must contain exactly one PICOHD.IMG. Both the original MAN HELP startup and the five-line v004 startup are accepted. A customised startup or unrecognised PATH.SYS stops the migration.

```powershell
git pull --ff-only; if ($?) { powershell -NoProfile -ExecutionPolicy Bypass -File .\Rebuild-2W.ps1 -PathImage }
```

Add -ImageOnly to skip the Pico SDK and Windows packaging. Each invocation starts a new timestamped directory under D:\downloads\PicoBuild\2W. The script prints the selected backup and the verified image path before compiling firmware. The release contains SD\PICOHD.IMG, all four ATR partitions, the D2 applications, startup files, manifest and checksums. The full build also creates Pico 2 W firmware and the Windows managers. It never flashes the board or writes to the SD reader.

The tests read the generated boot sectors, verify the loaded DOS code, run the command dispatcher, PATH.SYS, CLOCK.SYS, TIMESYNC and DARK using simulated CIO and SIO, and check D3 and D4 byte for byte against the input. The checksums apply to the specific build. File timestamps can vary between builds.
