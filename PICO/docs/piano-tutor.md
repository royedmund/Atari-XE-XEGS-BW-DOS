# Pico Piano Tutor V0.3

Native 64K XL/XE/XEGS program for the PicoSIO V0.6.8 AXIOM service. Use OPTION cold boot, D2:>TOOLS, stop other MIDI applications first. A fresh AXIOM session discards any previous volatile take. Save that take before leaving the previous application.

Six root-position natural-note triads, C4=60: C major, D minor, E minor, F major, G major, A minor. Right-hand 1 (thumb), 3 (middle), 5 (little finger). Treble staff with hollow whole-note heads, labelled G4 line and C4 ledger line; whole-note heads indicate the chord shape, not a timed exercise. Native 40x24 blue display with ROM font copied into RAM and additional staff glyphs. The shared 61-key display spans C2–C7 with patterned triads and inverse finger numbers. No claim of measuring fingers, hand technique, sustain or rhythm. Channel 1 exact MIDI note numbers only. Other channels still pass through AXIOM but are not scored. Release all keys before changing lesson or taking control; MIDI input can detect notes but not actual fingering.

| Key | Action |
| --- | --- |
| N / B | Next / previous chord |
| T | Release all keys first, reset local note tracker and drain queued events |
| R | Record new RAM take (replaces previous; release keys first) |
| P | Replay ready take |
| SPACE | Stop recording/playback |
| D | Load and play /TUTOR/PTDEMO.MID with an empty take. Use P to replay. |
| S | Save stopped ready take to a new TAKE####.MID in SD /TUTOR; no overwrite |
| ESC | Release AXIOM lease, discard volatile take and restore display |

The Pico schedules timestamped MIDI, forwards live input and handles note cleanup. The Atari consumes six RX events per batch using R/4, polls AXS! v2, posts Y/6, Y/2, Y/1 and uses Z/7 for demo and Z/8 for explicit Save New. Note-off and note-on velocity zero release notes; CC120/123 clear held state. A chord is correct only when exactly the three expected notes are held; V0.2 names wrong held notes explicitly (e.g. WRONG: F#4 C5), using scientific pitch notation with MIDI 60 = C4. Up to four wrong held notes are listed in ascending pitch order; + indicates more. If no wrong notes are held and the chord is incomplete, LAST WRONG shows the most recent wrong note-on until the next correct note-on, lesson change, tracker reset or transport reset. This preserves feedback for a short wrong tap. Correct chords take priority after releasing extras. Sharps are used for black-key names; pitch labels cover all 128 MIDI notes, C-1 through G9. Target note marks and exact-pitch matching are unchanged. Dropped/malformed counter changes disable feedback until release/reset. No scoring during replay. Playback is of the recorded performance; an optional original PTDEMO.MID can be played separately with JUKEBOX or MIDIPICO, avoiding replacement of a RAM take. No automatic advance, accompaniment, inversions, left-hand mode, sharp/flat chord lessons or persistent progress in V0.2. The demo uses six original elementary triads, not existing commercial songs.

Build from the repository root:

    python PICO/tools/build_piano_tutor.py build/ATARI/PIANOTUT.XEX --demo build/TUTOR/PTDEMO.MID

Transfer PIANOTUT.XEX into D2:>TOOLS using PCSYNC and File Manager. Create /TUTOR at the root of the SD card before saving. Copy PTDEMO.MID into it for D. No image rebuild needed for existing PICOHD v002. Included in future build_atari_suite.py output. Do not use concurrent MIDI/storage operations. AXIOM limits: 4096 channel events, 10 minutes; saved file uses existing safe create-new path; error status should be investigated without deleting recovery files. No D1 writes.

Instruction-level tests use mocked SIO and VBI; actual USB, display raster, DOS loading, finger visibility on CRT and SD saving require physical commissioning.

## Roland GAIA SH-01 setup — selected controller

The operator selected the GAIA SH-01 (37 velocity-sensitive keys) for the tutor. Standard 5-pin DIN MIDI is the initial commissioning path, using the existing Pico USB-MIDI interface; do not assume the GAIA USB computer port is supported by the native host. Use GAIA MIDI OUT -> adapter MIDI IN; adapter MIDI OUT -> SC-55 MIDI IN for the first tests. Keep the GAIA audio muted if listening to the SC-55, and set GAIA TX/RX channel to 1 (factory default), real velocity, arpeggiator and KEY HOLD off. Release keys before entering the tutor. The initial target span is MIDI note 60 (middle C) through 76 (E above high C), independent of the manufacturer's octave naming. Use OCTAVE UP/DOWN to bring this range into the physical 37-key keyboard; MIDIMON can verify note 60 (hex 3C). The tutor uses exact pitches rather than octave-equivalent chords in V0.1. Do not transpose patches or keyboard during the first exercise.

Alternatively connect adapter MIDI OUT to GAIA MIDI IN so the GAIA is both controller and playback sound module. With that return connection, use LOCAL SW OFF to avoid doubling locally generated notes; restore LOCAL SW ON for standalone use afterwards. The owner's manual p.51 describes holding CANCEL/SHIFT and pressing CENTER CANCEL (unlit = OFF). Do not enable additional MIDI routing loops. Existing AXIOM startup sends channel-1 bank 0/program 0 and panic; this selects GM piano on the SC-55 but may select/change a synth patch on the GAIA instead. Select a polyphonic, short-release sound, and confirm the output instrument before playing. No claim of GAIA USB class compatibility or physical test yet. All controls are Atari keys; no Axiom-specific transport controller is required.

Reference: [Roland GAIA SH-01 product specifications](https://www.roland.com/us/products/gaia_sh-01/) and [official owner's manual](https://www.roland.com/au/support/by_product/gaia_sh-01/owners_manuals/), pp.43–44, 51–52. The SC-55 remains optional; it is recommended for an acoustic-piano sound.

## Design references (no upstream source copied)

- [Orfeo](https://github.com/Squarebow/Orfeo) — chord explorer and live chord detection (GPL-3.0).
- [OpenKeys](https://github.com/PaulJoshi/OpenKeys) — practice with MIDI/microphone feedback (MIT).
- [Sightread](https://github.com/sightread/sightread) — piano-learning interface (GPL-3.0).
- [Piano Trainer](https://github.com/ZaneH/piano-trainer) — interactive scale reference (MIT).
- [Piano Tutor](https://github.com/wrengit/Piano-Tutor) — interactive JavaScript piano; licence not verified.
- [PIanoAI](https://github.com/schollz/pianoai) — real-time learning/accompaniment (GPL-3.0).

Use ideas, not copied code. Native implementation is independent and reuses our own existing MIDI transport. Later: two-hand chord positions, inversion and key selection, guided demonstration within the tutor without replacing practice recordings, progression exercises, adjustable tempo and optional timing assessment.
