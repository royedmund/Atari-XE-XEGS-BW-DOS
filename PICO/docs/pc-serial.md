# PC serial upload — V0.4.7 candidate

Experimental UART1 service; not compiled or validated on hardware. Enable only with ATARI_PC_SERIAL=ON and ATARI_FILE_TRANSFER=ON. Original SIO port UART0 (GP0/1, COMMAND GP2), SPI0 SD GP16–19 and native USB-MIDI remain unchanged. Do not alter the frozen original repository.

## Hardware

MAX3232-type RS-232 module: VCC to 3V3 OUT (physical 36), GND to pin 8, TXIN to GP4/pin 6, RXOUT to GP5/pin 7. Leave CTS and RTS disconnected. Verify actual IC supports 3.3 V and check DB9 DTE/DCE pinout before connecting the PC. Use a genuine USB-to-RS232 adapter if necessary, not a USB-TTL adapter connected through RS232 levels. Never connect DB9 voltage levels to GPIO.

115200 baud, 8N1, no flow control. Reference: [official Pico pinout](https://pip-assets.raspberrypi.com/categories/1005-raspberry-pi-pico-2/documents/RP-008301-DS-1-Pico-2-Pinout.pdf), [MAX3232](https://www.ti.com/product/MAX3232).

## Operation

Create /TRANSFER on the FAT card if absent. Keep the Atari idle at BW-DOS prompt; stop MIDI playback/live apps and finish existing IMPORT2/EXPORT2 or firmware operations. During upload the Atari SIO service deliberately does not answer commands: do not use Atari drives until upload finishes. SD access is on core 0; FatFs latency and SIO/USB timing require real-hardware validation. No change to the boot/HD/ATR files.

From repository root in Windows PowerShell:

    python -m pip install pyserial
    python PICO/tools/pc_upload.py COM5
    python PICO/tools/pc_upload.py COM5 D:\Downloads\TEST.XEX

Replace COM5 with the actual port. Upload puts TEST.XEX in /TRANSFER on FAT32. Use IMPORT2.XEX to copy it into the chosen writable Atari drive (D2, D3, D4 or D8). Existing files are refused on the PC side; the Atari client has its own Y/N confirmation. Download/export, /MIDI direct upload, Atari 850 R: emulation and actual RespeQt compatibility are separate future features.

## Wire protocol

ASCII LF-terminated request lines, one outstanding at a time. CR ignored. PING -> PICO-PC 1. PUT NAME SIZE CRC32 (decimal size, exactly eight hex digits CRC32 IEEE) creates new SERPART.TMP only if target does not exist. DATA OFFSET HEX (decimal sequential byte offset, 1–128 bytes represented as hex). END checks size and full CRC32, syncs/closes and renames; ABORT closes and removes owned staging. OK or ERR reason after each request. 10 s inactivity abort. No retries/pipelining; after ambiguous END response verify destination before retry. Stale staging after power loss/SD failure is deliberately not overwritten: inspect and remove manually with Pico off. Maximum 8,388,480 bytes. No authentication; local trusted serial link only.

## Build

Use same known-working updater configuration plus the opt-in switch and next unused version. Example assuming V0.4.6 is highest installed:

    cmake -S PICO/firmware -B build-pc-047 -G Ninja -DPICO_BOARD=pico2 -DPICO_FATFS_PATH="D:/Downloads/pico_fatfs" -DATARI_BUILD_UPDATER=ON -DATARI_UPDATE_FLASH=ON -DATARI_UPDATE_TBYB=ON -DATARI_DISK_WRITE=ON -DATARI_SD_PLAYER=ON -DATARI_TRACKER=ON -DATARI_FOUR_DRIVES=ON -DATARI_PICOHD=ON -DATARI_MIDIMON=ON -DATARI_FILE_TRANSFER=ON -DATARI_PC_SERIAL=ON -DATARI_FW_MAJOR=0 -DATARI_FW_MINOR=4 -DATARI_FW_PATCH=7
    cmake --build build-pc-047 --target atari_sio_updater
    python PICO/tools/package_update.py build-pc-047/atari_sio_updater.bin build-pc-047/UPDATE/ATARISIO.UPD

Do not flash until build/partition/version checks pass. Retain working firmware and spare SD image. Test PING; 0, 1, 128, 129-byte and larger files; CRC mismatch; existing destination; timeout/abort; interrupted power; then import to D4, export/compare SHA256, verify boot and MIDI regression. Do not claim full SIO2PC compatibility: [historical SIO2PC notes](https://github.com/TobiasVanDyk/Atari600XL-Upgrades/blob/master/SIO2PC.txt) describe PC disk-drive emulation, not this upload service.

## V0.5.10 / File Manager V0.4.6 — SD MIDI exchange

The remote selector adds **SD MIDI**, fixed to FAT32 `0:/MIDI/` (not D3). Upload and download selected 8.3 .MID files directly, with existing overwrite confirmation, staging/CRC and download CRC checks. Existing firmware upload rules remain: SMF header checked by the PC uploader, maximum 64 KiB for MIDI uploads; larger existing MIDI files may be downloaded up to the general transfer limit (8,388,480 bytes). This is file exchange, not a change to playback compatibility. Existing MIDI directory must exist. No directory creation, deletion or arbitrary path access. Hidden/system entries and non-MID files are excluded from the MIDI listing; protected targets cannot be replaced. Up to 1023 eligible entries per complete listing (1024 requests including EOF), as with TRANSFER.

Protocol 2 remains unchanged for legacy clients: LIST <index>, GET <name>, PUT[R] TRANSFER/MIDI, READ/CLOSE/END. New read-only capability SDCAPS returns SD TRANSFER MIDI; LIST MIDI <index> and GET MIDI <name> select the fixed MIDI namespace. The GUI probes SDCAPS before using SD MIDI, and fails clearly on earlier firmware without falling back to TRANSFER. D1/D8 protection, D2–D4 staged writes and PCSYNC are unchanged. No cold reboot is needed for ordinary SD file exchange. Stop all playback, recording and live MIDI apps and close files before transfer. Respect HD PENDING/RECOVERY; never bypass locks. No change to PICOHD v002. Retain the SD backup; test upload/download and SHA-256 roundtrip with PTDEMO.MID first, then test Jukebox directory refresh. Hardware commissioning pending.

Build V0.5.10 and updated Windows executable with:

    powershell -ExecutionPolicy Bypass -File PICO/tools/build_pc_suite.ps1 -Minor 5 -Patch 10 -BuildDir build-pc-0510-midi -ExperimentalHDWrite -Terminal -WindowsExe

## Windows File Manager V0.4.7 — SD UPDATE

The remote selector includes SD UPDATE (fixed physical FAT SD directory `0:/UPDATE/`). Existing firmware (including GAIA 0.6.0/0.6.1) already accepts `PUT[R] UPDATE ATARISIO.UPD`. No new firmware required. Only a single `ATARISIO.UPD` is allowed; the existing client validates project marker, format, SHA-256 and strictly newer version before PUT. Overwrite requires explicit Yes; No attempts non-overwrite PUT, Cancel sends nothing. The SD UPDATE view is upload-only: the firmware does not offer UPDATE listing or GET; the displayed Uploaded row is a completed transfer receipt, not a live listing. Directory must already exist. Upload does not flash, launch PICOUPD or request a reboot. Use Atari PICOUPD.XEX separately; retain known-working firmware and backups. HD locks, D1/D8 protection, SD MIDI and other routes remain unchanged. Host protocol regression checks cover new and replacement PUT, invalid selection, older/bad package rejection, data integrity, no LIST/GET, and no auto-install. Physical Windows/serial commissioning pending.

PowerShell from repository root (adjust path and port):

    python .\PICO\tools\pc_upload.py COM12 "C:\Downloads\ATARISIO.UPD" --area UPDATE --overwrite
