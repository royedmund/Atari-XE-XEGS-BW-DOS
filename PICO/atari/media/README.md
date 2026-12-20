# Atari Media applications · 0.7.39 development kit

Based on the ideas of the FabGL example suite, but built from scratch
for BW-DOS, the shared Atari UI and Pico 2 W USB-MIDI/VGA services.
Install using the current VGA kit, or copy the four MID*.COM files to
D2:>MUSIC and NETTERM.COM to D2:>COMMS. Requires VGA trial 0.7.39;
the music clients also work with the Atari composite display alone
when a GFX session cannot be opened. Keep earlier applications and
firmware available during hardware commissioning.

| Program | Controls and function |
|---|---|
| MIDISYN | N next patch; 1–8 audition individual notes; P plays a chord/arpeggio demo; L loop; X stop |
| MIDIDRUM | N next preset; W/S choose lane, A/D choose step; SPACE cycles off/soft/normal/accent; P play once, L loop, X stop |
| MIDISONG | N next original melody; P play, L loop, X stop |
| MIDISFX | N next original effect; P audition, L loop, X stop |
| NETTERM | HELP, INFO, JOIN, PING [HOST], TELNET HOST[:PORT], CLEAR; SELECT exit |

The music clients use SELECT or ESC to exit. Stop before editing or
changing presets. The shared scheduler stays on the Pico; no note
timing is dependent on Atari redraws. Edits are in memory only, and
choosing a different preset restores its original data.

The synth, songs and effects use GM channel 2. Drum lanes use GM
channel 10 (kick 36, snare 38, closed hat 42, clap 39). This is direct
MIDI, not VGAMULTI automatic instrument routing. For general GM drum
playback restore the SC-55 rhythm part's normal receive channel 10
if VGAMULTI disabled it. Use the correct external device receive
settings and test the RD-6 voice mapping independently; it may accept
a different snare key. Instruments generate all actual audio.
The sound effects use ordinary program, pitch-bend, modulation and
note messages, so results vary by module.

NETTERM reuses the RGB332 ANSI terminal and WIFI.CFG; no serial port.
It is a Telnet client, not an encrypted transport.

[SDK and full protocol](../../docs/media-sdk.md) ·
[Build and original content](../../tools/build_media.py) ·
[VGA kit](../../experimental/VGA/README.md).
