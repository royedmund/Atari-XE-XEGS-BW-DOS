# MULTI JUKEBOX 1.0 and Pico 2 W 0.7.19

The bench setup played the Yamaha EMT-10, Behringer RD-6 and Roland SC-55 together. Reseating a MIDI cable restored the Roland during testing.

Build with the [repository instructions](../../README.md). The image builder places MULTI.COM alongside JUKEBOX.COM in D2:>MUSIC. Existing users can install the 0.7.19 firmware using PICOUPD and transfer just MULTI.COM via PCSYNC. Back up the card first. For standalone builds run these commands from the repository root.

```sh
python PICO/tools/build_multi.py build/ATARI/MULTI.COM
python PICO/tools/multi_demos.py build/MIDI
```

Copy the generated folders under MIDI to the physical SD card's MIDI directory. Connect the Pico USB MIDI interface OUT to RD-6 IN, RD-6 OUT configured as THRU to EMT-10 IN, and EMT-10 THRU to SC-55 IN. Leave the MIDI return disconnected for playback. Mix the three audio outputs independently.

Set the EMT-10 to receive channel 1 with Omni off and program changes enabled. Set the RD-6 to channel 10 with the sequencer stopped. On the SC-55 leave ALL unlit and select parts 01 and 10 separately. Set MIDI CH to OFF for each. Restore 01 and 10 for Roland-only arrangements.

- Play PATCH/PATCH12.MID in original JUKEBOX to check the wiring.
- Play MULTI/AUTO12.MID in MULTI mode 2 to check automatic routing.
- Play ROLAND/SC55TEST.MID in either player for eight seconds of trumpet on channel 2 followed by two seconds each on 3–9 and 11–16. The meters show source events. Check reception on the Roland itself.

## Controls

1   Piano mode (default) reserves the Yamaha for four piano sounds.
2   All 12 enables the full mapping. Choose this for AUTO12.MID.
D   Toggle channel 10. Change mode or drums while stopped.
F   Browse folders. P or Return opens or plays. Space stops.
- / = or Up / Down move between entries. ESC exits.
R random, L loop, S skip errors. Meters display original song channels.
Play AUTO12.MID in mode 2. Expect the same arrangement as PATCH12.
This time the flute originates on 1 and the Yamaha melody on 5. Check
that the flute still comes from the Roland. Try mode 1 and D mute next.

5   MAPPING   /   ZERO-BASED MIDI PROGRAM BYTES

```
GM source     EMT-10
0             0  Piano 1
1             1  Piano 2
4             2  Electric Piano 1
5             3  Electric Piano 2
6             4  Harpsichord
24,25         5  Guitar
48,49         6  Strings
61            7  Brass
52,53         8  Choir
32            9  Upright Bass
33,34        10  Electric Bass
36,37        11  Slap Bass

```
A channel without a program defaults to GM 0. First qualifying note
claims the Yamaha until a program change, all-notes-off or track end.
An idle gap alone does not release ownership. Overlapping parts stay
on the Roland until reassigned. A program change ends held notes on
that source. Up to 14 independent Roland channels can be allocated.
Exhaustion stops the track with a transport error rather than layering.
Common controls are restored before first notes. This is a GM test,
without complete GS, RPN/NRPN or pre-note controller emulation.
SysEx is suppressed in MULTI so file resets cannot undo the setup.

GM drums -> RD-6
35/36 kick 36, 37/38/40 snare 40, 39 clap 39, 41/43/45 low tom 45,
47/48/50 high tom 50, 42/44 closed hat 42, 46 open hat 46,
49/51/52/53/55/57/59 cymbal 51. Other percussion is omitted.
No MIDI clock, pattern start or independent USB ports.

References
Yamaha EMT-10 User's Guide, Sending/Receiving Program Changes
https://www.notice-facile.com/en/manual/114744/yamaha%2Bemt-10-_f
Behringer RD-6 Quick Start Guide, MIDI note numbers
https://www.samodelka.ru/pictures/data/behringer_rd-6.pdf

