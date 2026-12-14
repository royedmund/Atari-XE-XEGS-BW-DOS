# PicoSIO Manager CLI — V0.4.8 commissioning

> Historical V0.4.8 commissioning record. For current V0.5.3 / File Manager V0.4.3 instructions, see the [Windows transfer guide and limitations](windows-transfer.md). Native filesystem writes require a cold restart of BOTH Pico and Atari after successful staging; ordinary SD transfers do not. D4 only, experimental.


Source candidate extending V0.4.7; same wiring and 115200 8N1. Keep Atari idle, stop MIDI, close file transfers, do not run updater while uploading. Firmware must first be installed via the existing SD/A/B route. Protocol 2 client is intentionally incompatible with protocol 1. Use this candidate only with matching client.

## Direct destinations

- TRANSFER: default, import using IMPORT2.XEX. Maximum 8,388,480 bytes.
- MIDI: .MID 8.3 names, maximum 64 KiB (existing player limit). Refresh Atari MIDI browser and reselect file after replacement.
- UPDATE: fixed ATARISIO.UPD, host validates package magic, SHA256, image size, embedded project marker and version newer than running firmware. Device checks size and transfer CRC32; existing Atari updater independently validates SHA256, project, partition and version before any flash. Serial replacement invalidates cached preflight. No automatic flash/reboot.

All directories must already exist. No path traversal, arbitrary FAT access, mounted ATR/PICOHD replacement, remote installation, or download in this revision. No authentication: trusted local cable only. Replacement requires explicit --overwrite; existing read-only files refused. Verified staged data is closed before rename; old file renamed to SERPART.BAK, stage renamed into place, backup removed on success. FAT renames are not power-loss atomic. On error/power loss, do not blindly retry: power off, inspect SERPART.TMP and SERPART.BAK in the relevant directory, restore the old file if needed and remove remnants only after verification. Stale backup or stage refuses new upload. During upload Atari SIO deliberately does not respond.

## Build and package from repository root (PowerShell, single lines)

    cmake -S PICO/firmware -B build-pc-048 -G Ninja -DPICO_BOARD=pico2 -DPICO_FATFS_PATH="D:/Downloads/pico_fatfs" -DATARI_BUILD_UPDATER=ON -DATARI_UPDATE_FLASH=ON -DATARI_UPDATE_TBYB=ON -DATARI_DISK_WRITE=ON -DATARI_SD_PLAYER=ON -DATARI_TRACKER=ON -DATARI_FOUR_DRIVES=ON -DATARI_PICOHD=ON -DATARI_MIDIMON=ON -DATARI_FILE_TRANSFER=ON -DATARI_PC_SERIAL=ON -DATARI_FW_MAJOR=0 -DATARI_FW_MINOR=4 -DATARI_FW_PATCH=8
    cmake --build build-pc-048 --target atari_sio_updater
    python PICO/tools/package_update.py build-pc-048/atari_sio_updater.bin build-pc-048/UPDATE/ATARISIO.UPD

Check UF2 metadata and package version before first installation. Only use 0.4.8 if strictly newer than installed. Preserve working update and card backup. For later serial deployment build a higher version; do not attempt uploading 0.4.8 to a running 0.4.8 device.

    python -m pip install pyserial
    python PICO/tools/pc_upload.py COM5
    python PICO/tools/pc_upload.py COM5 D:\Downloads\TEST.XEX --overwrite
    python PICO/tools/pc_upload.py COM5 D:\Downloads\SONG1.MID --area MIDI --overwrite
    python PICO/tools/pc_upload.py COM5 D:\Downloads\ATARISIO.UPD --area UPDATE --overwrite

First test with spare SD and disposable files. Probe must show PICO-PC 2; FW 0.4.8. Verify binary payload by Atari IMPORT2 then EXPORT2 and independent hash, overwrite refusal and explicit replacement, stale staging protection, invalid CRC, timeout, firmware host rejection, updater preflight after replacement (do not confirm until reviewed), cold boot, disk read/write and MIDI playback. Actual compilation, host tests and physical testing not yet evidenced.

## Protocol delta

PING -> PICO-PC 2, INFO -> FW major.minor.patch. PUT AREA NAME SIZE CRC32 for new file; PUTR for explicit replacement. DATA OFFSET HEX, END, ABORT retain protocol 1 semantics. Host sends one command and waits for response; no pipelining. Future CLI/GUI: file download and listing, status, removable image staging/mount, Atari 850 R: support or RespeQt bridge, separately commissioned.
