# PICO Bus 1.0

PICO UI draws the screen. PICO Bus generates native 6502 subroutines for the existing Pico 2 SIO services. Both are linked at build time. The development branch's 0.6.5 firmware supplies the services. No firmware change or resident Atari driver is needed. A build missing an optional service can reject a call.

## Running PICOBUS.XEX

Run with other MIDI and terminal programs closed. The initial probes report firmware major/minor/patch in hex, USB state, MIDI flags, PC protocol version and terminal state. R repeats the probes. An ERROR row contains the OS status in hex. A status of 01 with ERROR means SIO succeeded but validation failed.

RETURN identifies the SH-01, reads its temporary patch and requests missing ranges once if the initial dump times out. Leave the front panel unchanged. This replaces the Pico's previous GAIA cache and edit history. No DT1, serial transmission, disk write, playback or flash command is sent. The bar reports confirmed blocks at summary boundaries. Firmware provides no continuous byte count during a pending dump. ESC restores the screen and stops monitoring. An already submitted read can continue to the firmware timeout.

## Calling convention

    from asm6502 import ASM
    import pico_bus as bus

    a = ASM(0x4000)
    a.a(0x20, 'pico_usb_status')
    a.i(0xc9, 1)
    a.r(0xd0, 'error')
    a.a(0xad, 0x6004)  # USB state
    a.e(0x60)
    a.label('error')
    a.i(0xa9, 255)
    a.e(0x60)
    bus.bind(a, 0x6000, 76, 'usb_status', 'midi_status', 'rs232_rx')
    code = a.finish()

Reserve writable buffer RAM and put emitted routines after a return or jump. The name passed to bind becomes a JSR target prefixed with pico_. Only requested routines are linked. Commands with the same service share code. Compatible calls reuse DCB setup. There is no zero-page allocation. A, X, Y and flags are scratch. Decimal mode is clear on return from SIO. Load A before midi_directory, midi_select or rs232_tx. All other named calls have fixed arguments.

A=1 indicates a valid reply envelope. Check service state and errors before using data. A=0 means ignore the entire buffer. Inspect DSTATS ($0303) for OS errors, 01 for failed protocol validation or 00 for a locally rejected index. A new call overwrites the reply. Copy needed data before reusing it. Use one foreground SIO caller, never invoke from a DLI, VBI, interrupt or nested disk handler. The OS owns the DCB for the duration of the call. The library adds no retries. The OS may retry a command, so delivery of side effects is uncertain after a transport failure.

## Service reference

All numbers below are decimal except the hexadecimal command and AUX values prefixed with $. Private device $6D, unit 1, read direction $40. Each entry lists the unprefixed binding names. Offsets are zero-based.

| Calls | Command and arguments | Reply and handling |
|---|---|---|
| identify | $49 | MIDI, 8 bytes. Major at 4, minor at 5, feature byte at 6, patch at 7 |
| usb_status, usb_scale | $55, $43 | USB! or SCAL, 8 bytes. Byte 4 is waiting 0, ready 1, playing 2, done 3 or error 4. Scale is audible and changes instrument settings. Check readiness first |
| pc_status | $66 | PCS! v2, 8 bytes. Firmware at 5–7 |
| sync_status, sync_arm, sync_cancel, sync_release | $68, AUX1 0–3, AUX2 $53 | SYN! v1, 8 bytes. State at 5. Arm reserves the maintenance session and may lock disk operations. Use only in the PC sync workflow |
| rs232_status, rs232_open9600, rs232_open19200, rs232_close, rs232_open4800 | $69, AUX1 0–4, AUX2 $54 | TRM! v1, 8 bytes. State, sticky errors and rate code at 5–7 |
| rs232_tx | $6A, A holds byte, AUX2 $54 | TRM! v1, 8 bytes. One raw byte per exchange |
| rs232_rx | $6B, AUX2 $54 | T v1, 68 bytes. Count at 2, errors at 3, up to 64 data bytes at 4. Error bits 0 and 1 report overflow and UART error |
| midi_input, midi_poll, midi_release, midi_piano, midi_axiom | $52, AUX1 0–4 | RXM! v1, 64 bytes. Flags at 5, event count at 6, queue depth at 7, dropped/bad totals at 8/12, six timestamped USB-MIDI packets maximum at 16. Discovery leaves events queued. Poll drains packets. Release discards queued events |
| seq_status, seq_stop, seq_play, seq_loop, seq_record | $59, AUX1 0/1/2/3/6, AUX2 1 | AXS! v2, 16 bytes. Mask byte 5 with $7F for state. Elapsed/duration at 8/12. Transport requires the active AXIOM lease |
| midi_directory | $44, A=0 refresh or 1–64 entry | DIR!, 40 bytes. Error/count/index/truncation at 4–7 and label at 8 |
| midi_play_no_drums | $50 with AUX1=10, AUX2=0 | Firmware 0.6.7. Same PLAY reply. Suppresses channel 10 voice events for one song. Never fall back to normal Play after rejection. |
| midi_select, midi_play, midi_status, midi_stop | $4E with A=1–64, $50, $51, $58 | PLAY, 8 bytes. State/error/slot/USB at 4–7. States 0–6 are idle, loading, loaded, playing, done, stopped and error |
| midi_peaks | $56 | TRK!, 56 bytes. Same first four status fields as PLAY, then 16 channel triples. Reading interval peaks consumes them |
| gaia_poll, gaia_identify, gaia_common, gaia_tone1, gaia_tone2, gaia_tone3, gaia_capture | $6C, AUX1 0–6 | GSH! v1, 76 bytes. State/device/operation/length at 5–8, payload at 10 |
| gaia_cached_common, gaia_cached_tone1, gaia_cached_tone2, gaia_cached_tone3, gaia_repair, gaia_version | $6C, AUX1 7–11 or 14 | Same GSH! frame. Always match the returned operation and expected terminal length. Version is an immediate four-byte capability reply |

The internal emit helper retains the existing editor and tutor ABIs for dynamic GAIA and AXIOM file operations. The editor still enforces its firmware check, allowlist and verification. USB calls cover the existing MIDI host. Arbitrary USB devices, raw SysEx writes and new UART protocols are outside this interface.

## Cooperative work on the Pico

- For GAIA, emit bus.capture_job(a, buffer, 76) once after application code. JSR job_start queues local work. JSR job_step once per foreground pass returns the current job_state in A. It issues at most one SIO exchange per pass. Polls wait at least six RTCLOK ticks after each reply and handle low-byte rollover. Each stage allows 119 polls after submission. This is a poll budget, not a wall-clock deadline.
- States are idle 0, running 1, complete 2, invalid reply or transport failure 3, poll limit 4 and device failure 5. job_op tracks identity 1, capture 6 or repair 11. job_count tracks confirmed blocks. Complete requires 25 blocks, 1,683 bytes and reason zero. Keep the buffer and device exclusively assigned to the job. Firmware supplies an operation code without a unique request ID. After an ambiguous failure check status before restarting.
- For SD playback, refresh the directory, select an entry, then poll midi_status until loaded and USB ready or done. Submit midi_play once. Verify state and selected slot. Poll the small status frame for normal updates and midi_peaks for visualisation. Request midi_stop once and check the resulting state. Jukebox demonstrates this pattern. The Pico schedules events while the Atari renders and handles keys.
- For live input, read midi_input before taking a lease. Flag bits 0–5 mean input available, playing, fault, lease, piano and AXIOM. Sustain the chosen mode with repeated calls to that same mode. Polling midi_poll during a live mode requests monitor mode. Watch dropped and malformed totals. Release on exit. Never share the queue with a second consumer.
- For serial work, start at 9600 on the established link. Open once, process bounded RX batches, check sticky errors and close on exit. Pace the sender. A 64-byte buffer cannot guarantee lossless sustained input. PC maintenance and raw terminal access are mutually exclusive.

The Pico handles USB timing, buffering, MIDI scheduling and GAIA validation. The Atari handles interaction and presentation between synchronous SIO calls. At 19,200 baud and 10 bits per byte, an 8-byte reply takes at least 4.2 ms on the wire, a 76-byte reply 39.6 ms, before command, handshake, checksum and OS delays. Large reads can span multiple frames. No hard real-time latency guarantee is implied. For new long jobs prefer a short status reply, job identifier, explicit cancellation and bounded result pages. These extensions require firmware support.

## Build and checks

Run `python PICO/tools/build_pico_suite.py` with py65 installed or `powershell -File .\PICO\tools\build_gaia.ps1 -Suite`. The targeted regression is `python PICO/tests/test_pico_bus.py`. The mock executes generated code on py65 and replaces the OS SIO vector. Physical SIO timing, USB disconnect, UART throughput and synthesiser behaviour require hardware verification.

## Tutor files in firmware 0.6.8

Z ($5A) returns the existing AXF! 40-byte reply. Operations 0–3 continue using /MIDI. Tutor operations use /TUTOR on the SD root and the same exclusive take gate. AUX2 4, 5 and 6 open chord groups A, B and C respectively. AUX1 zero loads the whole group. Indices 1–3 select individual chords, with 4 also valid for group C. AUX2 7 with AUX1 zero opens PTDEMO.MID. AUX2 8 with AUX1 zero saves the ready take under the next free TAKE####.MID. Create the directory first. Check error byte 4 before using the returned filename at byte 8. These calls never fall back to /MIDI.
