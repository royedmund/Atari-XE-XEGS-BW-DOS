# Ice-T PICO V0.2 — 48K native SIO port

Original Ice-T 1.1 (1995) by Itay Chamiel. [Upstream Ice-T](https://github.com/itaych/Ice-T), GPL-3.0, pinned commit b78f7e9e188ed0ea1202dec9d38218e2714808fa. This is an experimental derivative build recipe and serial adapter, not a claim of complete VT102/VT52/ANSI-BBS compatibility. The old 48K engine implements VT100-style display/keyboard features; the newer 128K XE edition is a separate source for later features. Build uses the upstream original 1024-byte font, full source and GPL license; modified complete source is included in CI artifact. No Atari 850 loader needed.

The hardware-tested Pico V0.5.6 terminal transport is reused; no firmware change. Preserve the 80-column renderer, keyboard, cursor, original VT100 escape engine, menus and scrollback. Replace serial open/status/read/write and terminal replies with private SIO commands; use the old 850 buffer reservation. Fixed 9600 8N1, no RTS/CTS. Mini-DOS, print, Xmodem, modem break, config file access and serial setting changes disabled at their UI entry points because raw mode blocks disk/other SIO. Original code remains for future development. No extra RAM assumed, but actual fixed memory map, custom VBI/SIO interoperability, and BW-DOS compatibility require commissioning. Startup checks RAM and MEMLO before main program load.

## Build

ATasm: https://github.com/CycoPH/atasm (CI pins dc6e3e3f3d159967ddeef425595b34edab4a3e3e). Install/build ATasm or use the CI artifact. From repo root with its executable path:

    python PICO/atari/icet-pico/build_icet.py --atasm D:/Downloads/atasm/src/atasm.exe --out build-icet-pico

The script clones the pinned upstream or accepts --upstream pointing at a clean pinned checkout. It builds original ICET48.XEX first, checks XEX structure, patches a separate source directory, builds ICETPICO.XEX, checks structure and prints SHA256. Output directory must not already exist. All corresponding source and license are in icet-pico-src. Do not redistribute binary without corresponding source and GPL license. Baseline original ICET48.XEX expects an R: handler; do not run it as the Pico port.

## Commissioning

First inspect in Altirra (original baseline with emulated 850; the port needs real Pico or a future private-SIO emulator). Back up SD, close all files, disable BASIC, preserve PCTERM. Upload ICETPICO.XEX with existing pc_upload.py and import into D2 using IMPORT2. Disconnect remote transmitter before launching; close Windows serial clients. Start ICETPICO from BW-DOS on disposable image. Original title/menu should appear; after startup open, select Terminal and connect PuTTY at 9600 8N1, no flow control. Send slow text, CR/LF, cursor movements and ANSI VT100 escape tests. Test keys and terminal replies. Normal exit through original menu Quit, now closes raw port and invokes Atari cold start; disconnect remote and power cycle both devices before using PC deployment again. Red border indicates transport failure: SELECT to cold start after close/lease wait. Do not use RESET mid-session. No reliable high-speed transfer claim: single-byte TX and destructive RX packets can duplicate/lose bytes on ambiguous SIO retries. Pace remote output. Test D1-D4 access after exit.

Next: validate 80-column rendering, VT100 DA/DSR/CPR, cursor and keyboard on hardware, then add VT52 and VT102/ANSI-BBS features from current Ice-T XE and optimise buffering. This first candidate does not implement full VT52, full VT102 or ANSI colour/BBS parity.

## 14 December continuation

The initial source build passed [CI 49260991510](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/runs/49260991510). Before hardware deployment, split the receive packet cache from short transmit/control acknowledgements: a terminal response or keyboard send must not overwrite unread bytes at a ring wrap. Also validate the returned 9600 rate code on open. No Pico firmware changes. Use the new build from this revision, not the initial artifact. Hardware validation remains outstanding.

## V0.2.1 — stock XEGS profile

Physical V0.2 startup reported No 48K (or remove cartridge), before serial OPEN. On XEGS BASIC and Missile Command ROM can cover $A000–$BFFF. First cold boot with OPTION held, keyboard attached, no external cartridge. The new INIT preserves OS ROM and other bank bits, sets PORTB bits 1/6 to hide built-in BASIC/game ROM, checks writable bytes in required RAM regions and restores each probe byte, restores the original bank mapping on failure. MEMLO and OS/self-test mapping still checked. The old expanded-memory test wrote $4000 and whole PORTB values; removed. No RAM-under-OS or expansion banking. Source removes inactive Mini-DOS/Xmodem, printing, config disk I/O, baud/stop-bit menus and unused 850 buffer padding. Receive ring gains the freed space; assembly must enforce at least 4096 bytes. Fixed 9600 8N1. VT52 no longer a project requirement; VT100/VT102 and ANSI text remain the target. Build with a fresh --out build-icet-pico-021. Do not install until CI passes; no firmware change. Physical test still required. If the RAM test still fails with OPTION boot, report exact message; do not bypass the check. XEGS mapping reference: https://www.atarimagazines.com/v7n4/firstlook.html and https://github.com/mamedev/mame/blob/master/src/mame/atari/atari400.cpp.

## V0.2.2 — responsiveness and fast startup

Operator confirmed V0.2 original title and 80-column menu on physical XEGS after OPTION cold boot, reporting slow load/operation. That photo still showed Mini-DOS, so it does not validate V0.2.1. Final V0.2.1 [CI 49267667472](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/runs/49267667472) passed (14,493 bytes vs V0.2 17,689 bytes).

V0.2.2 removes the splash/logo and acknowledgement wait, skips the duplicate initial screen clear, starts directly in the terminal, defaults to jump scrolling (fine scroll still selectable), and redraws the status clock only on a changed seconds digit or on entering terminal. Empty RX polls back off for two OS ticks (~40 ms PAL / 33 ms NTSC after completion); queued RX/TX is not deliberately throttled. This reduces idle SIO overhead but introduces a short idle receive latency. No firmware or SIO baud change. Timing improvements are expected, not measured on hardware. Full blocks still use synchronous SIO; a shorter status/block-TX protocol or high-speed disk SIO would require separately commissioned firmware.

The output is deliberately named ICET022.XEX to avoid accidentally running the older file: the photographed IMPORT2 V0.1 may not replace existing DOS files. Upload and import that unique name, OPTION cold boot, launch D2:ICET022.XEX, wait for terminal status before connecting remote. Shift-ESC opens menu, menu ESC then Quit closes/reboots. Preserve PCTERM and previous binaries. Use a new build output directory, e.g. --out build-icet-pico-022. Build/physical test required.
