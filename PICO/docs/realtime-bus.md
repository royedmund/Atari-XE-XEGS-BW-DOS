# PICO real-time bus (RT1) — development firmware

[Atari ↔ Pico programming guide and BASIC SDK](protocol.md)

The Atari remains the user interface and SIO bus master. MIDI timing, USB MIDI
transport, SMF parsing/streaming, program and drum routing, velocity sampling,
live receive buffering, MIDI thru, sequence recording/replay and GAIA SysEx
jobs run on the Pico. The Atari draws graphs and controls and scores tutor
exercises locally. DOS, command processing and input remain on the Atari.

RT1 is an additive binary protocol for the existing PICO Bus. It is
**polled real-time**, not an unsolicited interrupt or DMA protocol. USB timing
does not depend on the Atari display refresh rate.

## Transport

Use Atari OS SIOV ($E459), device $6D, unit 1, read direction $40. The
standard Atari command/data checksum and ACK/COMPLETE/NAK framing still
apply. Every RT1 reply is exactly 40 bytes. Set AUX1 to the operation,
AUX2 to zero, and use a one-second SIO timeout. All multibyte legacy fields
retain their existing layout. Do not issue writes to the RT opcode.

| Command | AUX1 | Reply | Ownership |
| --- | ---: | --- | --- |
| $73 | 0 | RT1! discovery/status | Read-only; does not start or stop MIDI/Wi-Fi, close VGA, or take over disk maintenance |
| $73 | 1 | RT1! player snapshot | Requires active MIDI, no Wi-Fi, no file/firmware maintenance |
| $73 | Other | NAK | No service state change |

Discovery is the negotiation step. Validate the OS result, magic, operation
echo and field ranges; then check the capability bit. Unknown firmware will
NAK the request. Fall back to the previous wire service once per session.
Do not resend a timed-out destructive poll: the Pico may already have consumed
its interval peaks. A new poll is a new sampling interval.

## Byte layout

| Offset (decimal) | Contents |
| ---: | --- |
| 0–3 | ASCII RT1! (version 1) |
| 4–6 | Player state, error/flags, selected slot (same as TRK!) |
| 7 | USB state: 0 wait, 1 ready, 2 playing, 3 done, 4 error |
| 8–23 | 16 interval peak velocities, 0–127, source channels 1–16 |
| 24–28 | ASCII elapsed MM:SS |
| 29–33 | ASCII total MM:SS |
| 34 | Progress in 20 steps (0–20) |
| 35 | Reply sequence modulo 256, wraps through zero |
| 36 | Capability bits: 0 combined player, 1 MIDI RX, 2 Wi-Fi, 3 GAIA, 4 GFX1 (VGA 0.7.38+), 5 MUS1 (VGA 0.7.39+) |
| 37 | Owner/status bits: 0 MIDI active, 1 Wi-Fi/display active (includes GFX1), 2 maintenance busy |
| 38 | Operation echo |
| 39 | Reserved, zero |

Discovery leaves player-only fields zero. The player snapshot drains the
same atomic peak latches as legacy V; a client must use one or the other,
not both. Counter and channel samples are individually atomic but the
packet is not a sample-accurate simultaneous capture. Display time follows
the existing 99:59 display limit. The Pico continues its USB work while
the Atari renders the last received values.

## Common service operations

Applications use the generated `pico_bus.py` calls rather than their own
DCB writers. RT1 is the discovery/status layer; existing service-specific
data planes remain stable and are not tunnelled through RT1.

| Service | Legacy command | Payload / role |
| --- | --- | --- |
| USB/MIDI discovery and diagnostics | I, U, C | MIDI, USB!, SCAL |
| MIDI input / release / live modes | R | RXM! v1, bounded event batch and counters |
| Recorder / sequencer | Y, Z | AXS! v2 transport; AXF! SD file operations |
| Playback/catalogue | D, N, P, Q, X | DIR!, PLAY; browse, select, play, status, stop |
| Legacy telemetry | V, M | TRK! 56 bytes, META 40 bytes |
| GAIA patch/device jobs | l | GSH! v1 incremental capture/edit/reply |
| Network/terminal | q | WF1 48-byte Wi-Fi status, keys, display rows and session operations |
| PC file sharing maintenance | h (AUX2 $53) | SYN! v1 status, arm, cancel, release |
| Firmware updates | F, G, H, J | FWUP; existing updater protocol |

See [PICO Bus](pico-bus.md) for the exact service AUX values, layouts and
calls. Maintain one SIO transaction in flight. Yield between polls and
keep UI navigation responsive. Do not poll MIDI while a terminal, PCSYNC
transfer or firmware update owns resources. No change to the existing
exclusive MIDI/Wi-Fi handover policy.

## Clients and compatibility

- Atari-only JUKEBOX and MULTI negotiate RT1 once after their legacy
  readiness check. An accepted RT1 player poll replaces both separate
  meter and clock exchanges; a single reply is 40 bytes rather than
  56 bytes plus a periodic 40-byte META call. This is a wire-size
  improvement, not a measured hardware frame-rate claim.
- PICOBUS shows the capability/owner bytes in hex and reports LEGACY when
  the service is absent.
- VGAMULTI, VGAMUSIC and VGAPLAY retain their existing VGA wire protocol
  and client binaries. All existing MIDI, terminal and disk commands
  are retained; RT1 does not switch display modes.
- New firmware builds: standard 0.7.20 and VGA 0.7.35, both development
  updates. For a VGA installation on 0.7.34, use only the newer VGA build;
  the standard build is a separate non-VGA target, not a downgrade path.

Host tests cover RT1 layout, capability and ownership gating, sequence wrap,
old-firmware rejection, malformed response fallback, combined time/meter
rendering, and 6502 application behaviour. Real Atari/Pico hardware timing,
simultaneous operation under load and the first full hardware update are
still commissioning work.
