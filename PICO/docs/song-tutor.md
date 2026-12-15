# Pico Song Tutor V0.3

A separate native mixed-mode Atari application alongside PIANOTUT V0.2. Existing PicoSIO AXIOM transport (tested protocol baseline V0.5.9), no firmware changes. Save any previous practice take before exiting the previous MIDI application: entering SONGTUT starts a fresh AXIOM session. The demo uses its own volatile take; no recording/save function in this companion yet. PIANOTUT retains recording and replay.

## Beginner lessons
All notes in a single octave C3–A3 (MIDI 48–57, scientific pitch naming). No sharps, octave crossing, timing grading or two-hand requirement. Set GAIA channel 1, arpeggiator/hold off; verify C3 via MIDIMON (hex 30). C–G five-finger right-hand position, thumb=1, index=2, middle=3, ring=4, little=5. Twinkle introduces A3: shift the hand slightly for A, then return to G; do not stretch. Simplified Mary Had a Little Lamb (four phrases), Ode to Joy opening theme (four), Twinkle Twinkle (six). The uncluttered practice screen shows song, phrase, step, next note, suggested finger, full 37-key keyboard and short feedback. Staff/chord/beat tables are deliberately hidden in this version. The full reference keyboard is C2–C5 (MIDI 36–72), 22 white and 15 black keys; verify the leftmost GAIA key sends 36 using MIDIMON, adjust OCTAVE if needed. All lessons remain C3–A3. Chord hints remain in the source data for future review; demos and scoring are melody only. No claim to measure fingers or rhythm.

| Key | Action |
| --- | --- |
| 1 / 2 / 3 | Mary / Ode / Twinkle |
| D | Listen to entire selected tune (90 BPM) |
| L | Listen to selected phrase |
| N / B | Next / previous phrase |
| A | Toggle automatic next phrase (ON at launch) |
| W | Whole-song practice, automatic phrase transition |
| T | Release all keys, reset/retry phrase or whole song |
| SPACE | Stop demo |
| ESC | Exit, release MIDI lease and reopen the normal DOS text editor |

Play the highlighted note, then release it to advance. V0.3 starts with AUTO ON: after the final correct release, the next phrase begins immediately, without N. At the last phrase it stops at SONG COMPLETE, never switches to another song. A toggles manual/automatic advancement; enabling AUTO at a completed non-final phrase starts the next phrase. W still runs whole-song practice independently of AUTO. N/B and T remain available. Repeated notes require separate presses. Wrong note name and octave displayed; extra held notes invalidate a step. Release all keys before changing lessons or listening. During demonstration no scoring; when it ends, release all keys and practise. Input loss requires T reset. V0.2 shows an approximate demonstration key cue derived from Pico elapsed-millisecond telemetry and the generated demo's note durations. It is a visual guide, not actual MIDI output feedback, and requires unmodified TUT*.MID files. No adjustable tempo or actual chord accompaniment. The generated MIDI files are original simplified arrangements of public-domain melodies.

## Build and install

    python PICO/tools/build_song_tutor.py build/ATARI/SONGTUT.XEX --demos build/MIDI/SONGTUT

Copy SONGTUT.XEX to D2:>TOOLS; copy the 17 TUT*.MID files from build/MIDI/SONGTUT directly to SD /MIDI, not D3 or /TRANSFER. Use SD MIDI in File Manager V0.4.6 with firmware V0.5.10, or direct Windows SD copy with devices powered off. Older firmware supports CLI MIDI upload. The existing Pico directory snapshot exposes the first 64 eligible files; if a demo is missing due to truncation, back up the library and move other songs temporarily off the SD card, not delete them. Practice remains usable without demos. Do not overwrite any pre-existing files of the same names without checking them.

Demo file commands Z/0, Z/1, Y/2; R/4 renews the lease during scanning and playback. No new firmware, storage writes, or hard-drive image rebuild. Old chord tutor unchanged. Tests mock SIO and 6502, not real USB/DOS/ANTIC. Real-hardware display and phrase completion demonstrated on 15 December 2026; remaining transport and demo synchronisation tests are not yet documented.

## V0.2 graphics

ANTIC mode 2 text (six rows above and six below) and mode F bitmap (320×96, 3840 bytes at $9000–$9EFF). Full 192 visible scanlines, normal width, monochrome high contrast to minimise colour artefacts. Separate LMS for the bitmap and bottom text, no 4 KiB DMA boundary crossing. The white keys have labels and lower bevels; black keys are drawn in 2/3 groups over the white keys. A patterned key face and upward arrow mark the exact target. Incremental XOR masks restore the old key and draw the new key only when the target changes. All 37 pitches are shown; lessons intentionally target natural notes only. OPTION cold boot required as before. The operator's photograph confirms the full keyboard raster and note-label rendering on the XEGS; automated tests compare the actual bitmap bytes, note transitions and demo cue selection.

## Real-hardware milestone — 15 December 2026

The operator's photograph shows SONGTUT V0.2 on the XEGS with Ode to Joy (opening theme), phrase 2/4, step 7/7, and `PHRASE COMPLETE! N NEXT`. The full C2–C5 keyboard is visible. This records the display and phrase completion, not a comprehensive hardware regression test.

## V0.3 exit repair

ESC releases the AXIOM lease (R/2), disables tutor DMA and removes the highlight. The previous display-list RAM may have been overwritten by the loaded bitmap, so simply restoring its pointer is not sufficient. CIO CLOSE #0 followed by OPEN #0,12,0,"E:" rebuilds the OS text display; an ATASCII $7D clear-screen command resets it. Restore the original colours and clear the keyboard latch, then return to the caller (no cold boot, no changes to RAMTOP or other IOCBs). A failed editor OPEN falls back to saved display shadows; a nonstandard editor may still need RESET. Automated tests mock the editor and check normal, demo and fatal exits; actual BW-DOS screen restoration still needs physical testing.
