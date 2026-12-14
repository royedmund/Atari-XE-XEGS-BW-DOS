# KALEIDO V1.0 — Atari Dazzler tribute

A standalone original 6502 demo inspired by Li-Chen Wang's 1976 Kaleidoscope for the Cromemco Dazzler. Historical reference: [Smithsonian collection](https://www.si.edu/object/software-distributed-cromemco-dazzler-kaleidoscope%3Anmah_1423437). No original 8080 source is used.

Uses a 64x64 drawing area in an 80x192 GTIA Graphics 10 display; a custom ANTIC display list repeats each logical row three times. Eight-way reflected random walk, 256-point rolling trail, nine colour registers, two animation steps per vertical blank. Silent, no SIO or disk access in the animation. The screen and trail buffers occupy $6000-$6BFF; code starts $4000, display list $5000. No Pico firmware changes. Run standalone with BASIC disabled, no resident application using those addresses.

Controls: SELECT pause/resume, OPTION clear and reseed, START or ESC exit and restore original OS display shadows. Use a moving display, not a prolonged paused image, on a CRT. This is not a guarantee against burn-in.

Build and test from repo root:

    python PICO/atari/demos/kaleido/test_kaleido.py
    python PICO/atari/demos/kaleido/build_kaleido.py KALEIDO.XEX

Expected size 1379 bytes. Local instruction-level test passed 300 animation frames, reflection symmetry, colour limits, margins, pause/resume, reseed and display restoration. Real ANTIC/GTIA timing and DOS return are not emulated by the test; Altirra and physical XEGS validation remain pending.

Upload with existing Windows File Manager or pc_upload.py, import into D2 and launch from BW-DOS. Keep existing Ice-T work and Pico firmware unchanged.

## Physical demonstration

14 December 2026: operator successfully displayed the colourful symmetrical kaleidoscope on the real Atari XEGS. Visual rendering confirmed; physical key/exit behaviour not separately recorded.
