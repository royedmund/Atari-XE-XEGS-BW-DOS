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
