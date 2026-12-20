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
| MIDIDRUM 1.1 | RD-6, eight 16-step lanes; N next preset; W/S choose lane, A/D choose step; SPACE cycles off/soft/normal/accent; P play once, L loop, X stop |
| MIDISONG | N next original melody; P play, L loop, X stop |
| MIDISFX | N next original effect; P audition, L loop, X stop |
| NETTERM | HELP, INFO, JOIN, PING [HOST], TELNET HOST[:PORT], CLEAR; SELECT exit |

The music clients use SELECT or ESC to exit. Stop before editing or
changing presets. The shared scheduler stays on the Pico; no note
timing is dependent on Atari redraws. Edits are in memory only, and
choosing a different preset restores its original data.

The synth, songs and effects use GM channel 2. MIDIDRUM 1.1 is
specifically for the **Behringer RD-6**, not a General MIDI drum kit.
No new firmware is required if VGA 0.7.39 is installed.

### RD-6 setup and voice grid

Use the existing Pico USB-MIDI adapter to RD-6 MIDI IN (or a supported
direct USB-MIDI connection). Set the RD-6 MIDI receive channel to 10:
hold FUNCTION and press PATTERN GROUP, choose receive (IN) using PATTERN
GROUP, then select step key 10. Stop the RD-6's internal sequencer.
The Atari/Pico sequencer sends the drum triggers; the RD-6 generates
the analogue audio. If the SC-55 receives the same DIN stream, keep
its channel-10 rhythm part disabled to avoid doubling the drum hits.
The application does not reconfigure the SC-55 or send SysEx.

| Lane | RD-6 voice | MIDI note | Hex |
|---|---|---:|---|
| KICK | Bass drum | 36 | 24 |
| SNARE | Snare drum | 40 | 28 |
| LOW TOM | Low tom | 45 | 2D |
| HI TOM | High tom | 50 | 32 |
| CLAP | Clap | 39 | 27 |
| CYMBAL | Cymbal | 51 | 33 |
| OPEN HH | Open hi-hat | 46 | 2E |
| CLOS HH | Closed hi-hat | 42 | 2A |

Source: [RD-6 Quick Start Guide, pp. 52–53](https://mediadl.musictribe.com/media/PLM/data/docs/RD-6/RD-6_QSG_WW.pdf).
The snare is MIDI note **40**, not GM acoustic snare 38. All eight
voices are individually editable on Atari composite and VGA. Four
rhythm presets plus VOICE CHECK (one isolated hit per voice) are
included. The soft, normal and accent choices send MIDI velocities
55, 92 and 120; actual accent behaviour and response depend on the
RD-6 hardware, and require listening tests.

MUS1 sends one slot for each of the 128 steps/voices, with explicit
Note Off in an empty slot. It releases active keys before retriggers,
on rests and when stopping or finishing. This fits the existing clip
format without a firmware change. The Pico's timer is the rhythm
clock; no MIDI clock, transport or RD-6 internal pattern memory is
changed. Do not run the RD-6 internal sequencer simultaneously.
This is direct MIDI, not VGAMULTI automatic instrument routing.

The sound effects use ordinary program, pitch-bend, modulation and
note messages, so results vary by module.

NETTERM reuses the RGB332 ANSI terminal and WIFI.CFG; no serial port.
It is a Telnet client, not an encrypted transport.

[SDK and full protocol](../../docs/media-sdk.md) ·
[Build and original content](../../tools/build_media.py) ·
[VGA kit](../../experimental/VGA/README.md).
