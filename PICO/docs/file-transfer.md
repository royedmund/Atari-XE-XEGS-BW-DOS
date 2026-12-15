# IMPORT2 / EXPORT2 commissioning — experimental V0.4.0

Native Atari 6502 file exchange utilities inspired by FreHD IMPORT2/CMD and EXPORT2/CMD, independently implemented. MIDIMON remains paused on midimon-v040. This branch is based on the V0.3.9 main baseline and four-drive starter documentation; it does not merge MIDIMON.

## SD and disk layout

Root BOOT.ATR (D1 protected), DEV.ATR (D2), MUSIC.ATR (D3), WORK.ATR (D4). With ATARI_FOUR_DRIVES=ON each disk has independent geometry, FatFs file handle, status and write protection. D2–D4 writes require ATARI_DISK_WRITE=ON and compatible writable ATR flags. Missing/invalid images do not answer. D1 remains the updater boot acceptance check. All images currently require 720 x 128-byte sectors. Existing single-drive targets keep their previous behaviour. MIDI playback still uses /MIDI, updater uses /UPDATE/ATARISIO.UPD. Add /TRANSFER manually. All four images and FAT file service are accessed on core 0 only.

## File service protocol

Device $6D unit 1, SIO 19,200. Commands $60–$65. Names are 13-byte zero-padded uppercase Atari 8.3 (A–Z first, A–Z/0–9 thereafter, optional 1–3 character extension); no arbitrary paths, wildcards, reserved XFERPART.TMP or overwrite. Files are restricted to /TRANSFER.

| Command | Direction | Length | AUX | Meaning |
|---|---|---|---|---|
| $60 | read | 8 | 0 | XFER signature, protocol 1, block size 128, mode 0/1/2, reserved |
| $61 | write | 13 | 0 | Open FAT file for import |
| $62 | read | 130 | block index | Count byte, zero reserved byte, 128 data bytes; count 0 at EOF |
| $63 | write | 13 | 0 | Create export staging file (no replacement) |
| $64 | write | 130 | block index | Count 1–128, zero reserved, padded binary bytes |
| $65 | read | 8 | 0 abort / 1 finish | Close or commit; XFER reply |

Import reads indexed blocks. Export uses sequential blocks, tolerates exact duplicate previous block, and renames staging XFERPART.TMP only after successful sync/close. No filesystem transaction across ATR and FAT: failed import can leave a partial destination; interrupted export can leave staging file, requiring manual recovery. No timeout on abandoned session; restart Pico if active. Reject transfer during playback/updater writes and reject starting playback or firmware flash while transfer is active. No arbitrary filename renaming, folder traversal or batch copy yet. Maximum protocol file size 8,388,480 bytes; actual capacity limited by DOS XE/ATR. Existing MIDI playback and update paths unchanged. No real USB/SIO timing or RP2350 SDK build validation yet.

## Atari client

IMPORT2.XEX and EXPORT2.XEX use Atari OS CIO binary GET/PUT characters on IOCB 1, no BASIC. One common filename on both sides; select drive 2–4 for import or 1–4 for export. Import probes destination and only DOS error 170 permits create. Export refuses existing FAT destination. Use DOS XE Load Binary File. Both binaries and complete generator/mock tests delivered separately in IMPORT-EXPORT-source.zip; archive not yet imported into GitHub. Mocked 6502 tests executed for 0, 1, 127, 128, 129, 256, 257, 8193 byte files in both directions, existing-file refusal, name/drive validation and SIO error cleanup. Actual DOS XE CIO behaviour and physical testing remain pending.

Delivered IMPORT2.XEX 1976 bytes SHA256 d69cd3b58cf87b90f80f7e84fc669ede98ac20abf2b5e5ac514bd2f4617300c1; EXPORT2.XEX 1888 bytes SHA256 eb0a1966fa1cb06f6c90386e70508026165955d4d73563e6f134236b39a65609. DEV-TRANSFER.ATR reconstructed from uploaded four-drive starter DEV with nine original file payloads preserved and two new XEXs; directory metadata regenerated; 255 free 250-byte blocks. Private image, not checked in. Do not overwrite an existing modified DEV without backup.

## Build

```powershell
git fetch origin file-transfer-v040
git worktree add --detach D:\Downloads\Atari-XE-Midi-Player-transfer FETCH_HEAD
cd D:\Downloads\Atari-XE-Midi-Player-transfer
cmake -S firmware -B build-transfer-040 -G Ninja -DPICO_BOARD=pico2 -DPICO_FATFS_PATH="D:/Downloads/pico_fatfs" -DATARI_BUILD_UPDATER=ON -DATARI_UPDATE_FLASH=ON -DATARI_UPDATE_TBYB=ON -DATARI_DISK_WRITE=ON -DATARI_SD_PLAYER=ON -DATARI_TRACKER=ON -DATARI_FOUR_DRIVES=ON -DATARI_FILE_TRANSFER=ON -DATARI_FW_MAJOR=0 -DATARI_FW_MINOR=4 -DATARI_FW_PATCH=0
cmake --build build-transfer-040 --target atari_sio_updater
& $picotool info -a .\build-transfer-040\atari_sio_updater.uf2
python .\tools\package_update.py .\build-transfer-040\atari_sio_updater.bin .\build-transfer-040\UPDATE\ATARISIO.UPD
```

Version 0.4.0, ROM 0.1024. Review build/package logs before flashing. The updater requires strictly increasing versions, so do not install both different V0.4.0 candidates consecutively; assign next version when integrating MIDIMON. Preserve working V0.3.9, card images and old package. First verify disk directories and D4 read/write, D1 protection. Create /TRANSFER and put XFERTEST.BIN (259 bytes; bytes 0–255 then 00 9B FF; SHA256 d23f00ca17b59ee2a069eaefc4009bd2d0653f2d5d744cf48c86cd304e2b6309). Import to D4. Power down and rename SD source to backup, then export from D4 to /TRANSFER. Compare hashes. Validate duplicates, disk-full/error recovery, cold boot and MIDI playback before promotion.

## Current BW-DOS client update (IMPORT2 V0.4)

The Atari-side source, tested binaries and build instructions are now tracked under [PICO/atari/bwtools/transfer](../atari/bwtools/transfer/README.md). IMPORT2 asks for Y/[N] before overwriting an existing Atari destination (RETURN preserves it), supports D8, and displays proportional copy progress from the existing $67 directory file size, falling back to an activity marker if unavailable. Use the current build artifact rather than historical checked-in V0.3 binaries. EXPORT2 still refuses replacement of existing FAT files. The earlier commissioning instructions above are historical. Firmware and disk images are unchanged.
