# Pico Chord Tutor V0.1

Native Atari XEGS / XL / XE 64K, using the same SONGTUT V0.3 ANTIC F 320×96 keyboard bitmap and mixed 40-column text, incremental key XOR patches, AXIOM transport and CIO E: exit restoration. Existing SONGTUT and PIANOTUT applications retain their modes. No firmware update or PICOHD image rebuild. Use channel 1, GAIA leftmost key C2 (MIDI 36), OPTION cold boot, arpeggiator and hold off.

## Lessons
All chords within C3–B3 (MIDI 48–59). Right-hand fingering (1 thumb, 2 index, 3 middle, 5 little). C major C3 E3 G3 (1-3-5); D minor D3 F3 A3 (1-3-5); E minor E3 G3 B3 (1-3-5); F major second inversion C3 F3 A3 (1-2-5); G major second inversion D3 G3 B3 (1-2-5); A minor first inversion C3 E3 A3 (1-2-5). Inversions chosen to avoid crossing octaves. No timing or physical fingering assessment.

1 major chords (C F G), 2 minor (Dm Em Am), 3 progression (C G Am F). The three target keys are highlighted simultaneously. HELD shows matching pitches out of three. Press all three together, in any order, at your own pace; exact held set is required, then release all to advance. Extra keys invalidate a match until exact three held; short incorrect taps are named. CC120/123 reset without scoring. No octave equivalence. Release keys before selecting a lesson, resetting, listening or exiting. AUTO ON by default; A toggles. N/B moves manually, T retries, W practises full group, D demonstrates whole group, L demonstrates current chord, SPACE stops, ESC returns to clean DOS screen. Completion stops at end of group.

## Build

    python PICO/tools/build_chord_tutor.py build/ATARI/CHORDTUT.XEX --demos build/MIDI/CHORDTUT

Install XEX in D2:>TOOLS and optional 13 CHD*.MID demos into SD /MIDI. The latter are original simultaneous triad demonstrations; each chord lasts three beats at 90 BPM with a release gap. Approximate highlights use AXIOM elapsed telemetry. The existing 64-entry MIDI snapshot limit applies; if library is full, back up and temporarily move other files off SD. Practice doesn't require demos. Don't overwrite an unrelated file. No recording in this companion; PIANOTUT retains recording/save. Save previous volatile takes before starting any tutor.

The shared builder is exercised by both SONGTUT and CHORDTUT regression tests; tests simulate 6502, SIO, and CIO, not real hardware. Physical display, live USB and DOS return still need commissioning.

## Build checkpoint — 15 December 2026

Source revision `ac610e830fa04e274543e31731c17e1e3f23a616`: all five GitHub Actions workflows completed successfully.

- [Chord Tutor](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/runs/49525638693) (including Song Tutor and Piano Tutor regression tests)
- [Song Tutor](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/runs/49525638849)
- [MIDI Jukebox](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/runs/49525638699)
- [PicoSIO serial suite](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/runs/49525638683)
- [PICOHD offline consolidation](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/runs/49525638665)

[Compiled Chord Tutor V0.1 and 13 demo files](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/runs/49525638693/artifacts/16870444491). The suite integration is tested; the user's existing PICOHD v002 image remains unchanged. Real XEGS chord practice, demonstration playback and ESC restoration are not yet explicitly documented as tested.
