# Pico Song Tutor V0.1

A separate native 40-column Atari application alongside PIANOTUT V0.2. Existing PicoSIO AXIOM transport (tested protocol baseline V0.5.9), no firmware changes. Save any previous practice take before exiting the previous MIDI application: entering SONGTUT starts a fresh AXIOM session. The demo uses its own volatile take; no recording/save function in this companion yet. PIANOTUT retains recording and replay.

## Beginner lessons
All notes in a single octave C3–A3 (MIDI 48–57, scientific pitch naming). No sharps, octave crossing, timing grading or two-hand requirement. Set GAIA channel 1, arpeggiator/hold off; verify C3 via MIDIMON (hex 30). C–G five-finger right-hand position, thumb=1, index=2, middle=3, ring=4, little=5. Twinkle introduces A3: shift the hand slightly for A, then return to G; do not stretch. Simplified Mary Had a Little Lamb (four phrases), Ode to Joy opening theme (four), Twinkle Twinkle (six). Each phrase lists notes, beat counts, finger numbers, a bass-staff pitch guide and suggested chord names. The staff uses uniform pitch-only heads; beat row gives durations. Chord hints are for later accompaniment; demos and scoring are melody only. No claim to measure fingers or rhythm.

| Key | Action |
| --- | --- |
| 1 / 2 / 3 | Mary / Ode / Twinkle |
| D | Listen to entire selected tune (90 BPM) |
| L | Listen to selected phrase |
| N / B | Next / previous phrase |
| W | Whole-song practice, automatic phrase transition |
| T | Release all keys, reset/retry phrase or whole song |
| SPACE | Stop demo |
| ESC | Exit, release MIDI lease |

Play the highlighted note, then release it to advance. Repeated notes require separate presses. Wrong note name and octave displayed; extra held notes invalidate a step. Release all keys before changing lessons or listening. During demonstration no scoring; when it ends, release all keys and practise. Input loss requires T reset. For the first version there is no live cursor following the demo, adjustable tempo or actual chord accompaniment. The generated MIDI files are original simplified arrangements of public-domain melodies.

## Build and install

    python PICO/tools/build_song_tutor.py build/ATARI/SONGTUT.XEX --demos build/MIDI/SONGTUT

Copy SONGTUT.XEX to D2:>TOOLS; copy the 17 TUT*.MID files from build/MIDI/SONGTUT directly to SD /MIDI, not D3 or /TRANSFER. Use SD MIDI in File Manager V0.4.6 with firmware V0.5.10, or direct Windows SD copy with devices powered off. Older firmware supports CLI MIDI upload. The existing Pico directory snapshot exposes the first 64 eligible files; if a demo is missing due to truncation, back up the library and move other songs temporarily off the SD card, not delete them. Practice remains usable without demos. Do not overwrite any pre-existing files of the same names without checking them.

Demo file commands Z/0, Z/1, Y/2; R/4 renews the lease during scanning and playback. No new firmware, storage writes, or hard-drive image rebuild. Old chord tutor unchanged. Tests mock SIO and 6502, not real USB/DOS/ANTIC. Real hardware commissioning pending.
