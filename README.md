# BW-DOS 1.5

BW-DOS is a disk operating system for 8-bit ATARI computers with at
least 16kB RAM, and at least one disk drive. It is designed to be
compatible with SpartaDOS and to use as little memory as possible.
BW-DOS does not use extended RAM or the RAM under OS-ROM of XL/XE
machines, so it is compatible with software which uses these memory
spaces, such as the popular Turbo Basic, and others.

Hardcover book is available:

BW-DOS 1.5 - Manual and History\
Holger Janz & Jiří Bernášek\
ISBN-10: 3565419989\
ISBN-13: 978-3565419982\
[Epubli](https://www.epubli.com/shop/bw-dos-1-5-9783565419982)\
[Amazon](https://amzn.eu/d/0c3VG5L2)


Highlights:
- can be started from cartridges supporting executables files
- comes with manual pages for every command
- two command processors, one without internal commands but low MEMLO
- configurable drive to search for external commands
- recursive COPY/MOVE/DEL/SORTDIR/COMP commands
- powerful MOVE command to reorganize disks
- command FORMAT supports all known drives, including XF551 with 3.5 inch mod, 1050 Mini, ATR8000 etc.
- comes with MENU command for easy menu driven use
- comes with a handy text editor ED to edit batch files etc.
- powerful ramdisk RAMDISK.SYS supporting PORTB and Axlon extensions
- drivers for all common real-time clocks
- tool for listing, mounting, and unmountig partitions of APT compatible PBI devices

The ZIP archive contains all ATRs and the documentation. The archive name
contains the last revision date.

For list of all commands:

    MAN COMMANDS

For help of specific command e.g., DIR:

    MAN DIR

For list of short text for error codes:

    MAN ERRORS

The version 1.3 is the original version from 1995 by Jiri Bernasek
(BEWESOFT) Na Hrebenkach 42 150 00 Praha 5 Czech Republic.

This repository is dedicated to provide source code for BW-DOS and its tools.

The version 1.5 is the version that will be maintained in the future.

holgerjanz@abbuc.social

## PICO MIDI BW experiment

[Boot candidate and disk library](DISKS/README.md) · [Pico integration](PICO/README.md). The original Atari-XE-Midi-Player repository remains frozen. Initial BW-DOS single-density boot candidate is available as [DISKS/BOOT.ATR](DISKS/BOOT.ATR); recovery boot and PICOHD boot have since been demonstrated on real hardware.

## Central disk-image library

All standalone historical ATRs and future PICOHD/ATR builds are organised under [DISKS](DISKS/README.md). Original disk bytes are preserved. Generated system images remain local under DISKS/staging until validated and cleared for redistribution. See the [v001 build record](DISKS/build-records/picohd-v001.json).

## Firmware update library

All future PICO MIDI BW firmware update packages and version records belong in [PICOUPD](PICOUPD/README.md). The SD-card deployment path remains UPDATE/ATARISIO.UPD. V0.4.1 established PICOHD boot and playback; V0.4.2 demonstrated native MIDI receive; V0.4.3 piano forwarding is a compiled candidate awaiting physical validation.


## Atari 8-bit SIO Pico Drive/HD and MIDI system — development milestones

The project combines Pico 2 SIO disk emulation, BW-DOS, the private PICOHD container, native USB-MIDI input/output and Atari-side MIDI applications.

[Real-hardware milestone photographs](PICO/docs/milestone-gallery.md) · [13 December commissioning checkpoint](PICO/docs/checkpoint-2026-12-13.md) · [AXIOM Studio V0.3](PICO/docs/axiom-studio.md)

![BW-DOS boot](PICO/docs/images/milestones/bwdos-boot.webp) ![Blue MIDI player](PICO/docs/images/milestones/midipico-blue.webp) ![Native MIDI input](PICO/docs/images/milestones/midimon-rx.webp)

V0.4.4 update package generation was reported with checksums. PIANO.XEX was reported working on hardware; initial AXIOM protocol failure may have been caused by an older installed firmware, but its resolution has not been independently documented here. V0.4.5 adds RAM recording/playback in source; V0.4.6 adds LOOP, SD MIDI browsing, Open, Save New and confirmed Overwrite in source. The latest build and physical validation results have not yet been supplied. No new PICOHD image or firmware binary is included in this documentation checkpoint.

## BW-DOS 1.5 — PICO MIDI Edition: current Windows transfer tools

[Windows File Manager user guide, limitations and mandatory cold-boot procedure](PICO/docs/windows-transfer.md) · [V0.5.3 technical notes](PICO/docs/pc-hd-053.md)

Current development branch: Pico V0.5.4 / Windows File Manager V0.4.4 / PCSYNC.XEX V1.0. Native D4 writes are experimental; D1–D3 and D8 are read-only from Windows. PCSYNC coordinates installation and Atari cold start; without a successful PCSYNC handshake, **cold power-cycle both Pico and Atari after successful staging and before accessing disks.** SD TRANSFER uploads and read-only operations do not require this restart. REBOOT.XEX alone does not restart the Pico. Preserve backups and verify installed files after startup. Earlier sections describe historical milestones.

### PCSYNC commissioning checkpoint — 14 December 2026

Pico V0.5.4 / File Manager V0.4.4 / PCSYNC.XEX V1.0: [technical notes and hardware test record](PICO/docs/pcsync-054.md). Real Atari maintenance handshake, unchanged-file detection and byte-for-byte verification have been demonstrated. Automatic journal installation and actual Atari cold boot on a changed D4 file have now been confirmed on real hardware; post-reboot byte verification of this newly installed file and controlled recovery testing remain outstanding. D4 remains experimental; manual joint cold restart remains the fallback. [CI passed](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/runs/49229114766).


## PICO RS-232 terminal — development tangent

A native 80-column terminal for the Atari XL/XE/XEGS, using the Pico 2 SIO-to-RS-232 interface. Target modes: VT52, VT102 and ANSI-BBS. The existing Windows deployment protocol and D4 journal recovery remain separate. See [terminal port design](PICO/docs/rs232-terminal.md).

## Credits and related projects

### Atari 800 Emulator in a terminal or console

[Ivo van Poorten — AtariTerm](https://github.com/ivop/atariterm). GPL-2.0. A host-side Atari 800 emulator that renders its Atari display in a VT100/ANSI terminal or console; a useful related project, rather than a native Atari serial terminal.

### Ice-T XE - Telecommunications Software for the Atari 8-bit.

[Itay Chamiel — Ice-T](https://github.com/itaych/Ice-T). GPL-3.0. Native 80-column Atari terminal software with VT52, VT102 and ANSI-BBS emulation. The upstream 48K edition is the proposed starting point for the stock 64K XEGS port. Original authorship and licence must be retained in any distributed derivative.


### First serial terminal candidate

Pico V0.5.6 (opt-in `ATARI_PC_TERMINAL`), `PCTERM.XEX` V0.1 raw serial plain-text diagnostic. [Build and commissioning](PICO/docs/rs232-terminal.md#v056-terminal-transport-candidate--pcterm-v01). Ice-T port and full VT52/VT102/ANSI emulation remain next-stage work. D2/D3 PC writes remain disabled.
