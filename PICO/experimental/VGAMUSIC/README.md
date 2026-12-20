# VGAMUSIC.COM · Pico 2 W trial 0.7.27

**0.7.30:** [Global random playback kit](../VGARANDOM/README.md) selects folders and tracks across the SD MIDI tree; use its matched clients and firmware.


**0.7.29 update:** the [combined VGAMULTI kit](../VGAMULTI/README.md)
adds the white-on-blue status bars and blue headings to VGAMUSIC.
Use its matching firmware; the VGAMUSIC.COM client remains unchanged.

Use the [VGAMUSIC-0727 archive](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/vgamusic.yml).
This trial includes the 0.7.26 terminal changes, the existing VGAPLAY console
and the SD update staging fix. The regular builds remain separate.

## Installation

1. Finish any 0.7.26 testing first. Back up the SD card and PICOHD.IMG and
   keep your recovery files. With power off and a compatible A/B updater,
   put the 0.7.27 ATARISIO.UPD into the physical SD UPDATE folder.
2. Add VGAMUSIC.COM to D2:>MUSIC alongside VGAPLAY.COM using the offline
   image manager. Keep your MIDI files under MIDI on the physical SD card.
3. Safely eject the card and boot. Run D2:>TOOLS>PICOUPD once and let it
   finish. Check firmware version and drives before launching D2:>MUSIC>VGAMUSIC.
   Older firmware cannot answer the compact meter poll and the new client
   returns to DOS if the service is unavailable or the player is busy.

## Using the two displays

VGA keeps the VGAPLAY layout. P or Return plays or opens the selection.
Use minus and equals for previous and next, Space to stop, F for the
track/folder switch, U for parent, R for random, L for loop, S for skip,
D to toggle channel 10 and 1–5 to select the output profile while stopped.
Escape closes VGA and restores DOS. Leave the client running for controls
and playlist advance.

Composite shows only 16 vertical meters and channel labels 01–16 across
192 scanlines. Bars rise through green, yellow and red. The stopped display
keeps the labels and clears all bars. Test a file with drums on channel 10,
then stop, disable drums with D and replay. Check transitions, timing and
the return to DOS on hardware. Colours depend on the display and video standard.

![Emulated Atari display with example MIDI activity](meters.png)

Simulated input rendered from the 6502 client display memory. Colours are approximate.

## Division of work

The Pico reads and schedules MIDI, sends USB MIDI, tracks successful nonzero
Note On velocities, scales interval peaks to 0–23 and releases one segment
per 24 ms of elapsed time. These meters show MIDI activity. They cannot
measure audio loudness or how long the synthesiser sustains a note.
The Pico refreshes the VGA time and progress locally during meter polls.

The Atari operates the keyboard, directory and playlist controls and paints
the ANTIC 4 display. No MIDI stream, note numbers or velocity processing
are needed on the Atari. During steady playback the Atari polls SIO V with
AUX1=27 and AUX2=0. The 24-byte reply contains VU16, player state, error,
slot, USB state and 16 ready-to-draw heights. Control and directory operations
use separate existing commands. Legacy V with both AUX bytes zero still
returns 56 bytes. The clients use the same peak latch and run separately.

The workflow applies overlay.py to a temporary build tree after the VGA726
overlay. The C tests check peak collection and release. The py65 tests run
the generated Atari binary with simulated SIO in PAL and NTSC configurations.
Real hardware testing remains pending.
