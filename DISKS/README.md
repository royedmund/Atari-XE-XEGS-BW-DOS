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

## v003 — organised BW-DOS commands

Use a local checkout of main, Python 3.12 and Node.js 22. From the repository root, point --base at an offline copy of the backed-up image. Pick an unused output directory.

```powershell
python PICO/tools/picohd_v003.py --base "D:\downloads\PICOHD.IMG" "DISKS/staging/v003-$(Get-Date -Format yyyyMMdd-HHmmss)"
```

The builder creates PICOHD.IMG and MANIFEST.json. It does not write to your card or change the source. It removes the previous v002 startup block, keeps other startup commands, and uses the normal BW-DOS command search. D1 stays protected. D3 and D4 are compared byte for byte. Existing D2 XEX files migrate to COM names, including MIDIPICO when present. In the new image only, migration omits retired PCSTAT, PCTERM and project Ice-T binaries from D2 root, TOOLS and COMMS. Review any custom programs with those names first. Fresh builds omit the unused communications driver and its manual. Current suite files supersede older copies of the same command. Conflicting legacy versions or protected files stop the build. Check the manifest before using the new image.

| Directory | Commands |
| --- | --- |
| D2:>MUSIC | JUKEBOX, GAIA applications, MIDIDEV, tutors, MIDI tools, AXIOM and RMTMIDI |
| D2:>COMMS | PCSYNC, WIFISYNC, TELNET80 and the networking commands in the full release |
| D2:>TOOLS | File utilities, PICOBUS, PICOUPD, REBOOT, KALEIDO and other utilities |

Enter `D2:`, then `CD >MUSIC` and `JUKEBOX`. From another drive use `D2:>MUSIC>JUKEBOX`. The extension changes on installation only. The executable format and source build filenames stay compatible with XEX tools. D2 directories contain commands. SD-root /MIDI and /TUTOR contain songs and lessons respectively.

For a **clean image only**, replace `--base "D:\downloads\PICOHD.IMG"` with `--clean`. This uses the original A/B disks, starts with MAN HELP, and creates fresh D2, D3 and D4 volumes. It excludes legacy binaries unless supplied. The optional `--midipico PATH` accepts the exact MIDIPICO from the v002 manifest. The full BW-DOS distribution is available at https://github.com/HolgerJanz/BW-DOS. Keep personal images offline. Test on spare media with no pending HD journal. Host checks cover allocation, contents and the bootloader handoff, with physical boot testing still required.

## v002 — historical consolidated image

**15 December 2026 — local Windows 11 build passed.** The operator produced `DISKS/staging/picohd-v002-20261215-163630/PICOHD.IMG` (67,107,216 bytes), with 31 installed XEX files and 11 skipped optional filenames. Allocation, inventory and byte readback passed. D3 and D4 hashes match v001 exactly; D1 is protected. See [actual build record](build-records/picohd-v002.json) for the complete application inventory and SHA-256 checksums. The operator reported an SD backup before direct Windows SD deployment; cold boot, startup working directory and installed-card checksum have not been explicitly confirmed. The binary images and backup remain local.

The new offline builder clones an existing backed-up working PICOHD.IMG (v001 or a later working copy), rebuilds current Atari utilities, consolidates XEX applications into D2:>TOOLS, and preserves the existing D3 and D4 byte-for-byte. BW-DOS supports one DOS command search directory: retain D1:>DOS via DOSDRIVE 1 DOS and make D2:>TOOLS the active startup working directory. STARTUP.BAT is extended offline with ATASCII end-of-line bytes. D1 remains protected in the ATR header and private container flags; write protection is unchanged.

From the repository root, with Python and Node.js installed:

```powershell
python PICO/tools/rebuild_picohd.py DISKS/staging/picohd-v001/PICOHD.IMG "DISKS/staging/picohd-v002-$(Get-Date -Format yyyyMMdd-HHmmss)" --extra-tools "."
```

Prefer a recent offline backup of the working SD card's PICOHD.IMG in place of the v001 path if it contains newer files. If the baseline lacks MIDIPICO.XEX, supply an explicit XEX file or folder of your existing tested XEX binaries with --extra-tools. Directory scans report and skip invalid Atari 8.3 names and malformed XEX files, recording them in MANIFEST.json; explicitly supplied XEX files fail on invalid names or structure. Required legacy applications must still be present. The older MIDIPICO/PICOHD tools were delivered outside Git; they cannot be regenerated from the tracked sources. Current tracked generators take precedence. Existing root XEXs are copied into TOOLS (not deleted); existing unrelated D2 files are retained. A newer local version can be carried forward only for names not rebuilt by the current suite. No automatic migration or deletion of private files.

The output contains PICOHD.IMG, partitions/SYSTEM.ATR, DEV.ATR, MUSIC.ATR, WORK.ATR and MANIFEST.json with tool provenance and SHA256 values. It does not contain or copy MIDI files; keep the actual FAT32 /MIDI folder on SD. D3 retains its existing volume and data for general use; D4 retains work. Neither is reformatted. All four allocations and output bytes are verified before publishing a fresh staging directory. The real base image is not tracked or available to CI; synthetic full-size regression and application builds are automated, physical boot pending. Do not publish modified DOS disk images without permission.

Before deployment resolve any pending HD journal, shut down Atari/Pico, back up the entire SD card including /MIDI and /UPDATE, and test the new image on a spare card. Keep the previous PICOHD.IMG untouched. At boot verify D2 working directory is TOOLS, DOSDRIVE reports D1 DOS, run JUKEBOX.XEX, and confirm D1 remote upload is disabled. Older tools that use relative or D2-root paths remain at their original locations too. No firmware update needed.

## Historical build — v001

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
