# PICO RS-232 terminal — design and upstream selection

14 December 2026. Experimental tangent from V0.5.5; storage recovery implementation remains unchanged. This document defines a proposed port, not a built or tested terminal.

## References

- [Atari 800 Emulator in a terminal or console](https://github.com/ivop/atariterm), Ivo van Poorten, GPL-2.0, inspected commit [9e7b4f8](https://github.com/ivop/atariterm/tree/9e7b4f827a3f3f42efcc35eb3813fd0c543b51fa). Host-side C application using libatari800 and VT100/ANSI/Unicode output, requiring at least 48x31 terminal cells. Not an Atari-native emulator of a serial terminal.
- [Ice-T XE - Telecommunications Software for the Atari 8-bit.](https://github.com/itaych/Ice-T), Itay Chamiel, GPL-3.0, pinned commit [b78f7e9](https://github.com/itaych/Ice-T/tree/b78f7e9e188ed0ea1202dec9d38218e2714808fa), release 2.8.2 source. Upstream XE targets 128K+ RAM; the [48K 1.1 edition](https://github.com/itaych/Ice-T/tree/b78f7e9e188ed0ea1202dec9d38218e2714808fa/IceT-48K) fits the stock 64K XEGS in principle, subject to BW-DOS memory-map testing. 48K is VT100-oriented; full VT52/VT102/ANSI-BBS parity is a target, not an existing capability of this edition. Upstream warns about SpartaDOS compatibility; test BW-DOS with no cartridges and check MEMLO, zero page and fixed program/data regions. Do not assume DOS interoperability.
- [ATasm](https://github.com/CycoPH/atasm), upstream assembler. Build the 48K vtsend.asm entry point (not vt.asm, which prepends the original Atari 850 loader). Preserve upstream copyright and GPLv3 source/licence for the derivative; do not combine GPLv2-only code from AtariTerm with GPLv3 code without checking licence compatibility.

## Hardware and ownership

Atari XEGS -> SIO (UART0 GP0/GP1, COMMAND GP2, 19200) -> Pico 2 -> UART1 GP4 TX / GP5 RX -> MAX3232 -> external RS-232 host. Use existing wiring; match DTE/DCE and null modem as needed. No extra physical UART required for the first edition. Existing two-wire serial data and ground cannot supply real RTS/CTS, DTR/DSR, DCD; software flow control or paced sender needed for bursts. Start at 9600 8N1, then test 19200 and slower rates. The Windows upload service uses UART1 at 115200 8N1, so it cannot simultaneously own the physical port.

Separate modes:
- PC deployment default: existing protocol 2, existing locks and recovery gates.
- Terminal raw: exclusive, explicitly entered by Atari SIO only when storage, firmware, PCSYNC and transfer operations are idle, no recovery fault. Raw bytes must never reach PC command parser, including escape/control characters and newline-delimited strings resembling PUT/HDINSTALL. Use bounded RX/TX queues with overflow and UART error counters; no FatFs operations from interrupt.
- Initial release: explicit close or loss of Atari polling moves into quarantine; do not automatically reactivate deployment parsing on arbitrary remote data. Disconnect external host and perform a deliberate safe Pico restart to restore PC deployment. A raw session cannot start during a pending/armed journal or maintenance lock. Future explicit isolated mode switching requires additional validation.

## Proposed SIO ABI (not implemented)

Use unused private MIDI device $6D command $69, with explicit AUX2 tag $54 (T) for terminal discovery/control; reserve distinct command(s) for data. Confirm no conflict with future firmware extensions before implementation. Do not implement Atari 850 concurrent electrical protocol as if it were ordinary SIO polling.

Transport needs OPEN with selected rate, READ (bounded packet, valid byte count), WRITE (length and bytes with standard SIO checksums), STATUS (queue and error counters), CLOSE. Prefer acknowledged block operations over character-by-character polling. Test binary transparency, bounds, RX overflow, stale lease, lost acknowledgements and exclusive raw/parser ownership. Keep storage and MIDI unaffected; reject conflicting operations rather than silently changing mode.

## Port approach

1. Reproduce unmodified Ice-T 48K build from pinned upstream; baseline test in Altirra with an emulated 850 and real BW-DOS memory map.
2. Establish raw Pico SIO transport and a small diagnostic client before modifying Ice-T. Test loopback and PC/remote host exchange at 9600 and 19200.
3. Keep original terminal engine, 80-column bitmap display, keyboard, menus and scrollback. Patch the 48K serial-specific CIO call sites or implement an R: compatibility handler with correct memory reservation and status semantics. Source entry points: IceT-48K/vt12.asm ropen, close2, buffdo and break; vt22.asm outqit; other CIO paths in vt21/vt3. Existing calls include XIO 34 (modem control), 36 (format), 38 (translation), 40 (concurrent), CIO 13 (status; bcount at 747), 7 (read) and 11 (write). Full R: compatibility and modem signals are not promised; route only supported features and surface errors.
4. Bring over VT52 escape state and key mapping, selected VT102 differences and ANSI-BBS handling from src/vt2.asm and settings from src/vt3.asm. Fit and test within 64K (no expanded memory assumed). Preserve original 128K+ XE edition as a separate possible target rather than silently dropping features or importing incompatible code.
5. Test VT52 identify/cursor addressing, VT102 DA/DSR/CPR, cursor movement, line and screen erase, scroll region, wrap, reverse/bold, ANSI SGR subset, keyboard sequences, raw control bytes, local echo, pause, clean exit. Then test real serial OpenVMS login and other hosts. Defer file transfer protocols until terminal transport is reliable.

Proposed executable ICETPICO.XEX in D2:>TOOLS>. Future enhanced XE variant can retain more functionality. No source from upstream copied into this repository in this checkpoint, no executable generated, no firmware version changed. Keep V0.5.5 baseline and protected D2/D3 roadmap intact.


## V0.5.6 terminal transport candidate / PCTERM V0.1

First implementation, not yet physical commissioning. D2/D3 native PC writes remain disabled; the prior recovery implementation is retained. Build with -Terminal and without -RollbackTest:

    powershell -ExecutionPolicy Bypass -File PICO/tools/build_pc_suite.ps1 -Minor 5 -Patch 6 -BuildDir build-pc-056-terminal -ExperimentalHDWrite -Terminal -WindowsExe

Use disposable SD copy, finish and verify any prior journal before updating. Deploy update and PCTERM.XEX over PC transfer before connecting a remote host. Import PCTERM.XEX into D2 using IMPORT2.XEX. Close all files and serial clients; **disconnect the remote transmitter during boot and deployment**, then launch D2:PCTERM.XEX. Wait for READY before connecting or sending from the remote endpoint. Remote connection 9600 8N1, no hardware flow control, no local echo on Atari; use a paced sender. SELECT closes. After close or ten-second lease loss, UART stays quarantined: disconnect remote host and cold restart both devices to restore deployment. This is deliberate; never auto-detect terminal commands from the remote stream.

Private device $6D, AUX2=$54, SIO read direction $40 for all operations:
- $69 AUX1 0 discover, 1 open 9600, 2 open 19200, 3 close, 4 open 4800. 8-byte response TRM!, version 1, state (0 deployment, 1 raw, 2 quarantine), sticky error flags (bit0 RX overflow, bit1 UART errors), rate code. Client uses rate 1.
- $6A AUX1 raw byte, same 8-byte reply; no translation in firmware. SIO retries can duplicate sent bytes on ambiguous failure, not suitable for reliable file transfer.
- $6B AUX1 zero, 68-byte response T, version 1, count 0..64, sticky error flags, 64 bytes padded. Destructive dequeue, no retransmission guarantee. 4096-entry interrupt RX queue; host must pace bursts. Overflow or UART error causes client to report loss and close, not silently claim success.

While raw, normal SIO/PCSYNC and PC parser are blocked. On close or timeout normal Atari disk access resumes, but PC parser and PCSYNC remain disabled until restart. No terminal-specific filesystem writes. PCTERM is a plain 40-column keyboard/display diagnostic, with CR/LF conversion and basic backspace transmission, not a VT52/VT102/ANSI emulator. It uses a free CIO channel for K: and normal E: display. Test short lines, keyboard echo from remote, Return/Backspace, SELECT, quarantine and normal DOS access. No actual Ice-T source imported or modified at this stage; the next step is the pinned 48K baseline/port. Firmware CI and mocked CIO/SIO tests do not substitute for real hardware.

## Physical commissioning — PCTERM V0.1

Operator reports that PCTERM.XEX works with PuTTY in serial mode on the Windows computer. This establishes initial real-hardware Atari/Pico/RS-232 terminal interoperability. Detailed baud-rate stress tests, byte loss measurements, SELECT/quarantine verification and VT emulation remain separate tests. No new photographs or firmware changes in this record. Next step: Ice-T 48K baseline and native SIO port, retaining attribution and GPLv3 source.
