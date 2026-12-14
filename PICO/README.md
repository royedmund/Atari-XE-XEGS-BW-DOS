# BW-DOS / MiDi PICO experiment — 13 December 2026

This is an isolated copy of the original Atari-XE-Midi-Player file-transfer-v040 firmware at commit [b2f40b6](https://github.com/royedmund/Atari-XE-Midi-Player/commit/b2f40b68cbbb3d6a6c64e6b32b2e65445736aba9). The original project is frozen by operator instruction: **read only, no commits, branch changes, merges or deletions.** All new experimental work belongs here.

Copied firmware (including native USB notices), tests, packaging utility, earlier updater C prototype and historical transfer protocol notes. The separate Atari XEX generators and tested binaries were not tracked in the original repository, and are not copied here; use local copies only after checking compatibility. MIDIMON branch remains paused and was not imported. No firmware logic changed, compiled or flashed in this import.

## Current Windows transfer tools (14 December 2026)

See [Windows transfer guide and limitations](docs/windows-transfer.md) for V0.5.3 firmware / File Manager V0.4.3. **Native D4 writes must be staged, followed by a cold power cycle of both Pico and Atari, then verified.** D1–D3 and D8 remain read-only from Windows. Ordinary FAT32 TRANSFER uploads/downloads do not require a cold boot. REBOOT.XEX alone is insufficient; automatic reboot is not implemented. The following early commissioning sections are retained as historical records, not current deployment instructions.

## First test: no firmware change

Use a separate FAT32 SD card. BW-DOS 1.5 Single Density A and B each have 720 x 128-byte sectors (92,176 bytes including ATR header). These match the existing disk emulator's geometry. The regular BW-DOS 1.5.atr is 1,040 x 128 and is not supported by the current disk target. A is a candidate boot disk; actual BW-DOS boot is unverified.

From this repository root run:

    python PICO/tools/prepare_bw_sd.py DISKS/staging/bw15-test

This copies A as BOOT.ATR, B as DEV.ATR, creates MIDI, UPDATE, TRANSFER, and generates a hash manifest. MUSIC and WORK are optional inputs already formatted in BW-DOS (see --help). First inspect the candidate in Altirra; prepare separate BW-DOS data ATRs there. Do not use the physical Pico to format until its FORMAT/PERCOM support is implemented; current firmware handles S/R/P/W only. Keep DOS XE ATRs and live card unchanged. Copy staged files, not the staging directory, to the spare SD root.

If existing Pico firmware is already V0.4.0 file-transfer edition, no flash is needed for first boot attempt. If still V0.3.9, only D1 is available. Do not install two different V0.4.0 images consecutively; A/B updater requires strictly increasing versions. No update package is generated here. First check boot and DIR, then D2, subdirectory creation on disposable writable disks, binary read/write and cold-boot persistence. D1 is protected by four-drive firmware. Only enable writes to a disposable boot copy after assessing need.

## Filesystem and path considerations

BW-DOS supports SpartaDOS-style subdirectories. Local manual files [MD](../1.5/MAN/MD.MAN), [CD](../1.5/MAN/CD.MAN), [DIR](../1.5/MAN/DIR.MAN), [ERRORS](../1.5/MAN/ERRORS.MAN) establish > separators and error 170 (file not found). Example: MD D2:>TOOLS, CD D2:>TOOLS, DIR D2:>TOOLS>. Test actual commands on the mounted writable data disk. Existing IMPORT2 and EXPORT2 take a drive and 8.3 name only; verify root/current-directory semantics, CIO behaviour and DOS return codes before claiming compatibility. Full subdirectory path input is future work. FAT32 /TRANSFER remains distinct from BW-DOS directories inside ATR. Do not use the DOS XE-specific build_disks/validate_disks scripts with BW-DOS.

## Future build

Use the existing Pico SDK, GCC, CMake, Ninja and pico_fatfs. Firmware source is under PICO/firmware. Historical flags and protocol are in [file-transfer](docs/file-transfer.md); change CMake source path to PICO/firmware and package script to PICO/tools/package_update.py if building from repository root. Choose a new version only when required by an actual firmware change. The copied historical docs refer to the original worktree and private DOS XE images; they are not deployment instructions for this experiment.

## Selected next storage direction

[Virtual hard disk design](docs/picohd-design.md): bootable PICOHD.IMG with four logical BW-DOS partitions; replaces the four-large-ATR proposal. Implementation and testing pending.

## Experimental Windows RS-232 upload (V0.4.7 candidate)

[UART1 PC transfer hardware, protocol and commissioning](docs/pc-serial.md). Opt-in source only: transfer into FAT /TRANSFER, then use existing IMPORT2.XEX. Not an SIO2PC/RespeQt bridge; main USB-MIDI and SIO wiring unchanged. No firmware binary or hardware validation claimed.

### PicoSIO Manager CLI V0.4.8 candidate

[Direct application, MIDI and firmware deployment](docs/pc-deploy.md). Protocol 2 supersedes the experimental V0.4.7 protocol. No automatic firmware flash or mounted disk image replacement. Source only until SDK build and physical commissioning.
