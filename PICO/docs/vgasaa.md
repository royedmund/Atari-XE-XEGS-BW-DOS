# VGASAA.COM · Midi2SAA jukebox for Pico 2 W VGA8 0.7.43

Connect Pico USB host to the USB MIDI interface. Use its DIN OUT to the
gameport MIDI IN on the DOS PC. Use a proper gameport MIDI adapter.
Only Midi2SAA should receive this output. Disconnect other IN or THRU
devices. The Pico cannot identify a receiver over one-way DIN.

## First play

1. Back up the DOS preset bank. Put the supplied M2SPRE.CFG beside
   MIDI2SAA.EXE, start it from that directory and check the twelve slots.
   Use [Midi2SAA v2.2](https://github.com/royedmund/Midi2SAA-M2SPCT/tree/49feba9036d6064bab13c464aec4159bc388399c).
   Sound comes from the DOS sound card. The Atari sends performance data.
2. On your existing Pico 2 W A/B installation, back up the card. Copy
   ATARISIO.UPD to /UPDATE on the physical SD card and run D2:>TOOLS>PICOUPD.
   Confirm VGA8 0.7.43. Keep the original RGB111 wiring and populated disk.
3. Copy VGASAA.COM to D2:>MUSIC and VGA8DIAG.COM to D2:>COMMS inside
   PICOHD.IMG. Place your own .MID files in /MIDI on the physical card.
4. Exit sync mode. Run VGA8DIAG then VGASAA. Choose a melodic file and press
   Return. Check the DOS screen for F1 Bright Piano. Stop, press * and replay
   to check F2. The VGA screen shows the selected slot, not a device reply.

| Atari key | Action |
| --- | --- |
| - / = or Up / Down | Previous / next track |
| + / * or Left / Right | Previous / next preset while stopped |
| B / C | Previous / next source while stopped, skipping channel 10 |
| 0 | Return to MIX while stopped |
| P or Return / Space | Play or open / stop |
| F / U | Browse folders / go up |
| R / L / S | Random playlist across folders / loop / skip file errors |
| Esc | Stop and exit to DOS |

MIX combines melodic channels. SOLO isolates one source channel. Try solo
for dense scores and F12 Slap Bass. Mono mode follows the DOS note stack.
Percussion-only songs are silent. The Atari shows source-channel activity,
not individual chip voices. TAB on the DOS PC silences the synth in an emergency.

## What goes down the cable

The DOS parser ignores the channel nibble and has one shared preset.
At each song start the Pico sends CC120, modulation zero, centred bend
and Program Change 0–11 for F1–F12 on channel 1. File program changes,
bank selection, SysEx, channel 10 and unsupported controllers are suppressed.
Only solo forwards pitch bend and CC1 because they affect every voice.
Shared pitches sound once until the last source releases them. CC120 or
CC123 from a track releases that source only. Playback cleanup resets the
receiver. A lost connection may require TAB and a restart.

## M2SPRE.CFG

Each row contains a slot, quoted ASCII name and ten numbers. VGA strips
the optional numeric prefix and padding for display. Keep names within 17
characters and the complete quoted content within the DOS 19-byte limit.

| Field | Meaning |
| --- | --- |
| Slot / Name | 01–12, F1–F12 and the DOS preset label |
| VolL / VolR | Left and right levels, 0–15 |
| OctL / OctR | Octaves per chip, −2 to +2 |
| Chorus / LayerUp | Chip 1 detune / extra octave, each 0 or 1 |
| IsMono | 0 for polyphonic, 1 for mono |
| SusLvl | Held level, 0–15 |
| Decay | 0 for continuous, 1–255 for percussive decay |
| RelTail | Release 1–60 ticks, 16 approximately 240 ms |

The full settings stay on the PC. VGA uses a build-time copy. After customising
the bank in M2SPCT, update PICO/experimental/VGA/M2SPRE.CFG and run
`python PICO/experimental/VGA/saa_bank.py --write` before rebuilding VGA8.
This only updates the displayed settings. Slot selection works independently.

## PICO Bus and recovery

From idle, read VU16 (84) and open with SDK 93 ($4D, AUX1 94, AUX2 250).
Check the 40-byte META reply, bytes 4/5 echo AUX2/AUX1. Older firmware
rejects launch. No fallback to another player. While stopped SDK 94
($4D, AUX2 248) takes AUX1 = 16 × source index + zero-based slot.
Index 0 mixes, 1–9 select channels 1–9, 10–15 select 11–16. Example 251
selects F12 on source 16. Bad slots and busy changes fail. Same META reply.
The native and BASIC bindings use DCB timeout 2.

Use the existing folder browser, selection and random queue. After loading,
SDK 95 ($50, AUX1 94, AUX2 0) returns eight PLAY bytes with state, error,
slot and USB at offsets 4–7. The SIO core snapshots the selection for the
USB worker. This play request needs the VGASAA session. Poll 84 until done
or error. Use 38 to stop and 82 to close. After a timeout, stop and close
before reopening. Do not blindly repeat playback. The Pico keeps settings
only for this session. No DOS bank or SD file is written by the player.
