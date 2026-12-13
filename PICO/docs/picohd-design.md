# PICO MIDI BW virtual hard disk proposal

Operator selected PICOHD.IMG rather than four permanently separate maximum-size ATRs. This document records the design only, not implemented firmware. The previous large-ATR work was halted before any repository changes. Original Atari-XE-Midi-Player remains frozen.

## Boot and hardware

Keep existing Pico 2 SIO electrical interface and 19,200 bps initially. On startup the Pico opens one FAT32 backing file PICOHD.IMG, validates the partition table and presents the selected system partition as standard Atari SIO D1 ($31). The Atari OS reads the boot sectors from D1 normally, so no separate bootstrap ATR or custom Atari driver is required for ordinary boot/read/write once implemented. Preserve small DISKS/BOOT.ATR as independent rescue and commissioning media. Do not let missing/corrupt hard-disk metadata silently expose arbitrary file offsets. D1 protected by default; later explicit maintenance mode for system changes. D2-D4 writable with independent range checks. Retain MIDI, TRANSFER and UPDATE FAT32 directories. Core 0 owns FatFs, core 1 USB MIDI. Keep sync-on-write for first commissioning.

## Image design

Initial target: four logical BW-DOS partitions, up to 65,535 addressable logical sectors each, 256-byte normal sectors with first three boot transfers 128 bytes where required by OS and format. Approximately 64 MiB aggregate, less filesystem overhead. The exact usable maximum and geometry must be verified with BW-DOS 1.5 and image tools. Decide on actual APT layout (including 512-byte physical packing, partition metadata, logical sector mapping and bounds) after checking published APT specification and existing images. Do not call a proprietary partition table APT-compatible. If a simple private container is used for initial commissioning, document it distinctly. No native IDE+2 PBI emulation on existing SIO hardware. APT management commands in BW-DOS use PBI discovery, so custom SIO management utility or adapted APT tool required for dynamic mounts; normal disk access should not need it. Future partition count/drive assignment subject to OS and DOS limits.

## Atari BASIC and native binaries

BW-DOS 1.5 manual BASIC ON/OFF controls internal XL/XE BASIC without external cartridge and clears memory; CAR starts BASIC. Test SAVE/LOAD and LIST/ENTER with D4, and DOS return. BASIC ROM is on Atari, not copied to backing image. Test native XEX loading with normal command interpreter (LOAD ignores INIT/RUN vectors, so do not assume LOAD alone executes programs), memory ownership, IOCB and SIO behaviour. Existing PICOUPD, IMPORT2, EXPORT2, MIDIPICO and MIDIMON binaries/source were delivered separately and are not all in this repository. Import only authorised individual files, no DOS XE system image. Compatibility is a requirement, not established. PICOHD.XEX and FILEMAN.XEX are proposed.

## Commissioning gates

1. Confirm existing small BW-DOS boot candidate and BASIC.
2. Review APT specification and choose backing format; verify partition bounds, overflow, mixed-size sectors, read/write protection and host image integrity.
3. Implement ordinary SIO boot/read/write/status from PICOHD.IMG; validate host tests and real boot, all partitions, cold persistence and boundary sectors. Keep rescue ATR fallback explicit.
4. Test BASIC and native XEX applications. Add management commands only after stable disk access.
5. Retain MIDI regression and updater; any actual new firmware build version must exceed installed version. No firmware compiled, flashed, or image created as part of this design checkpoint.
