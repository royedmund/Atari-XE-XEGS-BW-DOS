# MIDIMON BW — receive commissioning

This optional integration copies the paused native MIDI receive service from the frozen Atari-XE-Midi-Player branch midimon-v040 at 5fdbc82ece226f5b34863eb5beddb38d5f181c7e. It preserves the PICOHD disk service, direct SD MIDI player, FAT TRANSFER service and firmware updater. The old repository is read-only. Independent diagnostic inspired by [Ivo van Poorten's MIDIMON](https://github.com/ivop/midimuse/tree/master/software/midimon). No legacy M: handler or upstream application code imported.

## Local build (new firmware embedded version 0.4.2)

Retain the working 0.4.1 package and back up PICOHD.IMG before installing another candidate. Stop playback and finish all disk writes. No disk image regeneration required.

```powershell
python .\PICO\tests\test_midimon.py
python .\PICO\tools\build_midimon.py .\MIDIMON.XEX
cmake -S PICO/firmware -B build-picohd-042 -G Ninja -DPICO_BOARD=pico2 -DPICO_FATFS_PATH="D:/Downloads/pico_fatfs" -DATARI_BUILD_UPDATER=ON -DATARI_UPDATE_FLASH=ON -DATARI_UPDATE_TBYB=ON -DATARI_DISK_WRITE=ON -DATARI_SD_PLAYER=ON -DATARI_TRACKER=ON -DATARI_FOUR_DRIVES=ON -DATARI_FILE_TRANSFER=ON -DATARI_PICOHD=ON -DATARI_MIDIMON=ON -DATARI_FW_MAJOR=0 -DATARI_FW_MINOR=4 -DATARI_FW_PATCH=2
cmake --build build-picohd-042 --target atari_sio_updater
picotool info -a .\build-picohd-042\atari_sio_updater.uf2
```

Expected ROM version 0.1026. Review tests, compilation and binary info before packaging or flashing. Package using PICO/tools/package_update.py into PICOUPD/0.4.2/ATARISIO.UPD. Runtime SD path UPDATE/ATARISIO.UPD. Copy MIDIMON.XEX to FAT TRANSFER and import via existing IMPORT2 into a writable BW-DOS drive, preferably D2:>TOOLS>. Do not overwrite working system images or player. Current utility accepts 8.3 name.

## First input test

Axiom 25 powered separately, DIN OUT -> LEKATO MIDI IN; LEKATO MIDI OUT -> SC-55 MIDI IN remains connected; USB adapter -> Pico USB host. Confirm keyboard is transmitting through its physical DIN port. Stop playback. Launch MIDIMON.XEX. Blue ANTIC text colours match player palette PF1=$9E PF2/BK=$94; original saved display state restored on ESC.

The R ($52) command on MIDI device $6D, unit 1 reads 64 bytes, AUX2=0. AUX1=0 discovery, 1 polls/drains at most six events and renews a two-second capture lease, 2 disables capture/discards queued events. RXM! v1 header: flags (01 input available, 02 playback, 04 fault, 08 lease), count, queue, 32-bit dropped/malformed counts; six records with uptime ms LE32 and four USB-MIDI bytes. Values displayed in hexadecimal. First middle C on channel 1 should produce 09 90 3C vv then 08 80 3C vv or 09 90 3C 00. Test velocity, modulation, bend, pads. R discards pending events, not counters. ESC exits. Monitor shows latest nonempty batch only; clock/active sensing may replace it. No MIDI THRU, recording, direct USB Axiom support or simultaneous input during playback. Receive fault requires replug; capture expires when polling stops. Existing USB implementation needs a supported OUT endpoint as well as IN. Dropped SIO responses lose a batch; not reliable recording. Preserve USB/core ownership. Old firmware lacks R and will report error.

## Status

Local SDK compilation and updated mock tests passed. On 13 December 2026 the operator demonstrated MIDIMON RX TEST 0.2 on the real Atari XEGS: flags $09 (input available and capture lease), zero dropped and malformed packets, two timestamped channel 1 Note On packets with zero velocity (release events). This confirms basic physical MIDI receive, not sustained throughput or all event classes. Broader regression tests remain pending. No firmware binary published.
