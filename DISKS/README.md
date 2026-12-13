# BW-DOS disk library

Original BW-DOS files at repository root and version directories are unchanged. upstream/ contains exact copies of the existing BW-DOS 1.5 single-density A and B blobs, organised here for the Pico experiment. These are existing repository distributions, not DOS XE images.

staging/ holds locally prepared disk sets. Do not publish live or private images; retain backups outside the staging directory. The frozen Atari-XE-Midi-Player repository is never changed. Its DOS XE disks are not copied here because they contain a different filesystem and private system software. Copy only independently authorised individual utilities into freshly formatted BW-DOS data images after compatibility checks.

| SD root | Role |
|---|---|
| BOOT.ATR | D1 BW-DOS candidate, protected by default |
| DEV.ATR | D2 development and tools |
| MUSIC.ATR | D3 MIDI compositions (later, formatted BW-DOS) |
| WORK.ATR | D4 user workspace (later, formatted BW-DOS) |
| MIDI/ | Pico direct FAT32 playback |
| UPDATE/ | Firmware update package, only if needed |
| TRANSFER/ | FAT32 exchange |

Example proposed internal paths: D2:>TOOLS>, D2:>SOURCE>, D3:>SONGS>, D4:>PROJECTS>. These are directories inside the BW-DOS filesystem, not SD FAT folders. See [PICO experiment](../PICO/README.md). Use a separate SD card and do not overwrite the working DOS XE card.

## First PICO MIDI BW boot candidate

[BOOT.ATR](BOOT.ATR) is derived from the existing BW-DOS 1.5 Single Density A image (Git blob 0a2f110a7f416e1c148e01aebaa8297d05840ef6). Only ATR header byte 15 bit 0 is set for write protection; all 720 disk sectors are preserved. Size 92,176 bytes; boot sector count 3; volume BWDOS15A; free sectors 24. Host sector-map inspection located DOS, MAN, CONFIG.BAT and STARTUP.BAT in the root, and DOS/XBW15.DOS (5,281 bytes) and DOS/XBW15CP.DOS (4,866 bytes). Boot sector points to map 579 for XBW15.DOS. STARTUP.BAT contains MAN HELP. No Pico utilities added yet. This is a geometry and selected filesystem inspection, not a complete filesystem integrity check or an emulator/physical boot test.

Copy BOOT.ATR to the root of a spare FAT32 SD card with power off; leave the existing DOS XE card untouched. Current Pico firmware expects this filename. Hold OPTION at Atari power-on to disable BASIC if needed. Confirm BW-DOS prompt, then VERS, DIR, and DIR D1:>DOS>. Do not format or flash during first boot. Only 3 KiB nominal free space: place MIDI applications and transfer utilities on a separately prepared DEV.ATR. Preserve this master and use a disposable copy for any future configuration changes.
