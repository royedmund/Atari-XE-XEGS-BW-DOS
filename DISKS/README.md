# DISKS — central disk-image library

All standalone ATR floppy images and PICOHD hard-drive images belong under this top-level directory. The frozen Atari-XE-Midi-Player repository is never changed.

| Path | Purpose |
|---|---|
| BOOT.ATR | Existing small BW-DOS recovery/boot candidate |
| upstream/ | Original BW-DOS master images, preserved byte-for-byte |
| upstream/1.0/, 1.1/, 1.3/, 1.4/, 1.5/ | Historical release and source disks |
| staging/<version>/ | Locally generated PICOHD.IMG, component ATRs, manifest and SD-card payload |
| releases/<version>/ | Validated, explicitly redistribution-cleared disk releases only |
| archive/<version>/ | Local superseded candidates and backups |
| manifest.json | Catalogue of tracked image blobs and original paths |
| build-records/ | Versioned build and validation records |

Original BW-DOS source/version directories and upstream ZIP distributions remain intact except that standalone ATR files have moved here. No ATR payload bytes were changed. Two identical duplicate A/B master paths were consolidated. The two master files consumed by the existing image builder retain their paths directly under upstream/.

## Current build — v001

The operator's Windows build on 13 December 2026 generated the real 67,107,216-byte PICOHD.IMG with four 65,535-sector BW-DOS partitions. Structural validation passed; physical boot is untested. See [record](build-records/picohd-v001.json). The build command is unchanged:

```powershell
python .\PICO\tools\build_picohd.py DISKS/staging/picohd-v001 --tools PICO/atari/build-bw-local
```

Do not rerun this command against an existing output directory; use a fresh versioned staging path for new builds. Actual local build layout:

```text
DISKS/staging/picohd-v001/
  PICOHD.IMG
  partitions/
    SYSTEM.ATR
    DEV.ATR
    MUSIC.ATR
    WORK.ATR
  MANIFEST.json
  DISKS/
  MIDI/
  TRANSFER/
  UPDATE/
```

Generated builds, live SD-card copies and private backups remain local. Staging and archive contents are ignored. Keep separately verified release versions and manifests; never overwrite a current image. A build is not a validated release until emulator/physical tests pass. The BW-DOS manual's redistribution conditions apply: do not publish altered BW-DOS distributions without appropriate permission. Only redistribution-cleared images may be published in releases/. Do not commit user work or private DOS XE images.

## Deployment is separate from repository storage

The runtime SD card keeps PICOHD.IMG at the FAT32 root, with MIDI/, TRANSFER/, UPDATE/, and optional DISKS/D8.ATR for removable media. FLOPPY.CFG selects the legacy floppy profile at cold boot; legacy ATR filenames are BOOT.ATR, DEV.ATR, MUSIC.ATR and WORK.ATR at the FAT32 root. Stock BW-DOS supports D1–D4 and D8. See [commissioning](../PICO/docs/picohd-commissioning.md). Keep the original DOS XE card untouched.

## First PICO MIDI BW boot candidate

[BOOT.ATR](BOOT.ATR) is derived from the existing BW-DOS 1.5 Single Density A image (Git blob 0a2f110a7f416e1c148e01aebaa8297d05840ef6). Only ATR header byte 15 bit 0 is set for write protection; all 720 disk sectors are preserved. Size 92,176 bytes; boot sector count 3; volume BWDOS15A; free sectors 24. Host sector-map inspection located DOS, MAN, CONFIG.BAT and STARTUP.BAT in the root, and DOS/XBW15.DOS (5,281 bytes) and DOS/XBW15CP.DOS (4,866 bytes). Boot sector points to map 579 for XBW15.DOS. STARTUP.BAT contains MAN HELP. No Pico utilities added yet. This is a geometry and selected filesystem inspection, not a complete filesystem integrity check or an emulator/physical boot test.

Copy BOOT.ATR to the root of a spare FAT32 SD card with power off; leave the existing DOS XE card untouched. Current Pico firmware expects this filename. Hold OPTION at Atari power-on to disable BASIC if needed. Confirm BW-DOS prompt, then VERS, DIR, and DIR D1:>DOS>. Do not format or flash during first boot. Only 3 KiB nominal free space: place MIDI applications and transfer utilities on a separately prepared DEV.ATR. Preserve this master and use a disposable copy for any future configuration changes.
