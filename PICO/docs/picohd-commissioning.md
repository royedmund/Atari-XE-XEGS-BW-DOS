# PICOHD commissioning — 13 December 2026

Status: initial firmware source and host-tested image/tool package. No RP2350 binary or physical Atari boot has been verified.

## Build profile

Stock BW-DOS 1.5 supports D1–D4 and D8. This baseline deliberately retains the original kernel. D1–D4 are four hard-disk partitions; D8 is the removable ATR. Expanded simultaneous floppy/partition drive numbering requires a separate kernel investigation. PICOHD1 is our private container, not IDE+2/APT.

Use the delivered PICO-MIDI-BW-v001-source-and-tools.zip (SHA256 21bf544e64221f51bff2924e0af587ad092f1c2c98fb03480903b8f0ebd99293) in this repository only. It includes the Python image builder, native tool generators, tests, project seed files and rebuilt XEX candidates. The archive is not stored in this commit. No modified BW-DOS distribution or hard-disk image is published. Generate the image locally using original upstream A/B ATRs, respecting the manual's redistribution conditions.

```powershell
python .\PICO\tests\test_picohd.py
python .\PICO\atari\bwtools\build_all.py PICO/atari/build-bw-local
python .\PICO\tools\build_picohd.py DISKS/staging/picohd-v001 --tools PICO/atari/build-bw-local
```

Expected image size: 67,107,216 bytes. Four 65,535-sector partitions; SYSTEM protected, DEV/MUSIC/WORK writable. Native SIO/CIO tools must be validated on real hardware. MIDIMON is deferred pending receive-firmware integration. The FAT32 MIDI and TRANSFER directories remain independent. FLOPPY.CFG selects legacy floppy boot mode on cold start. D8 removable image: DISKS/D8.ATR on SD. PICOHD.XEX is initially a read-only diagnostic; dynamic mounting is not implemented.

## Evidence and gates

Host partition-header C tests passed; synthetic image builder and file round-trip/sector map checks passed. Original A/B source allocation checks passed independently. Mocked native 6502 regression tests passed for the five XEX candidates, including transfer boundaries, player navigation and updater confirmation/cancellation/failure paths. Actual image creation from original A/B on Windows, Altirra boot, SDK compilation, and physical BASIC/CIO/SIO/USB verification remain commissioning gates. Never flash an unverified image. Do not modify the frozen Atari-XE-Midi-Player repository.

## Operator build checkpoint

13 December 2026: actual Windows build passed structural validation, produced all four full-size partitions and PICOHD.IMG (67,107,216 bytes). See [reported manifest](../../DISKS/build-records/picohd-v001.json). SDK compilation and physical testing are still pending. All image work remains under [DISKS](../../DISKS/README.md). Do not overwrite the successful v001 build.

## Firmware package storage

Use [PICOUPD](../../PICOUPD/README.md) for versioned update packages and commissioning records. The first candidate is embedded 0.4.1 (BW V0.1.0); no binary is published yet. Runtime SD path remains UPDATE/ATARISIO.UPD. Boot from the existing working disk and updater to install the reviewed package before testing PICOHD.IMG. The firmware mounts a valid PICOHD.IMG preferentially unless FLOPPY.CFG exists; an invalid image does not fall back silently.
