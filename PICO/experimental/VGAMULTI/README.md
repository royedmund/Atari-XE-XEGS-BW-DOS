# VGAMULTI.COM — multi-module VGA player (Pico 2 W trial 0.7.29)

**0.7.31:** [Automatic SC-55 setup](../VGASC55/README.md) turns off receive channels for parts 1 and 10 on VGAMULTI launch. Source channel 1 is reserved for the EMT-10 by default (EMT*), including after T reset. The manual SC-55 steps below apply to older firmware or verification.


**0.7.30:** [Global random playback kit](../VGARANDOM/README.md) selects folders and tracks across the SD MIDI tree; use its matched clients and firmware.


[Build and download the matched firmware and clients](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/vga-multi.yml).

VGAMULTI adds a live source-channel routing table to the VGAMUSIC dual-screen
player. The Pico handles MIDI file parsing, timing, program mapping, channel
allocation, USB MIDI and the VGA console. The Atari runs the keyboard, playlist
and full-screen 16-channel composite meters from the existing 24-byte VU16 reply.
Both music consoles share the DEC-style bitmap and the white-on-blue title,
path, selection and footer, with blue headings. ANSI colours in TERM80 are
unchanged.

| VGAMULTI | VGAMUSIC (same new colours) |
| --- | --- |
| ![VGAMULTI routed playback](preview.png) | ![VGAMUSIC playback](music-preview.png) |

These are simulated examples rendered by the firmware, not photographs.

## Wiring and installation

Reuse the [MULTI JUKEBOX bench setup](../../docs/multi-jukebox.md):
Pico USB MIDI OUT → RD-6 IN → RD-6 OUT set to THRU → EMT-10 IN →
EMT-10 THRU → SC-55 IN. EMT-10 receives channel 1, RD-6 receives channel
10, and SC-55 reception on parts 01 and 10 is OFF. Switch off Omni on the
Yamaha, enable program changes and stop the RD-6 sequencer. Mix audio separately.
These settings are essential: this is one shared MIDI bus, not three separate
USB ports. GAIA and FB-01 remain independent VGAMUSIC output profiles; they
are not additional simultaneous destinations on this bench configuration.

Back up the SD card and PICOHD.IMG. Use the 0.7.29 ATARISIO.UPD with the
compatible A/B updater in the physical SD UPDATE directory, and put
VGAMULTI.COM in D2:>MUSIC. Keep the original MULTI.COM and VGAMUSIC.COM;
the latter does not require a replacement binary for the colour change.
Run PICOUPD, check the firmware version and disk access, then launch
VGAMULTI. The client requires the matching firmware.

## Controls

| Key | Function |
| --- | --- |
| 1 / 2 | Piano / All 12 Yamaha patch modes |
| C / B | Next / previous source channel |
| E | Cycle the selected source policy (except channel 10) |
| T | Reset to default policies (0.7.31: source 1 EMT*, others AUTO; earlier firmware: all AUTO) |
| D | Enable / mute RD-6 percussion |
| P / Return | Play / open selected folder |
| Space | Stop |
| Minus / equals, Up / Down | Previous / next track |
| F / U | Tracks / folders, parent folder |
| R / L / S | Random, loop, skip errors |
| Esc | Close the player and restore BW-DOS |

Routing and device changes must be made while stopped. Policies are held
in RAM for the session, persist across tracks and reset on relaunch.

## Routing and patch display

- AUTO: existing automatic Yamaha/SC-55 allocation.
- SC55: force the selected melodic source onto an available SC-55 channel.
- EMT*: reserve the Yamaha for that source; the selected Yamaha mode must
  support its GM patch, otherwise use SC-55. Selecting EMT* for another
  source returns the previous preference to AUTO.
- MUTE: suppress the source.
- Channel 10: reserved for RD-6, with existing GM percussion note translation.
  Unsupported percussion is omitted. D disables it.

SRC is the MIDI file channel; MODULE and CH show the actual destination
module and DIN channel allocated during playback. PATCH shows the actual
zero-based MIDI program byte sent to the module. Dashes denote not yet
allocated; RD-6 has no melodic patch. SC-55 uses channels 2–9 and 11–16.
The Yamaha is single-part and the existing Piano/All 12 GM-to-Yamaha map
is retained. This is policy routing, not an unrestricted patch-number editor.
The composite bars represent velocity peaks for original song channels,
not audio measurements, and muted sources do not light their bars.

## Testing

Use PATCH/PATCH12.MID in JUKEBOX to check wiring, then choose All 12
and MULTI/AUTO12.MID in VGAMULTI. Check that the flute on source channel
1 is routed to SC-55 and the eligible Yamaha sound on source 5 goes to
EMT-10. Stop, select source 5, cycle its policy and replay. Test MUTE,
D and T, track changes, folders and Esc. Check the SC-55 using
ROLAND/SC55TEST.MID. The workflow builds matching clients and firmware
and runs host routing/rendering and Atari PAL/NTSC emulation tests.
Real hardware verification is still required.
