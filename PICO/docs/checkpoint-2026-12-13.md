# Hardware and build checkpoint — 13 December 2026

Operator evidence from real Atari XEGS / Sony Trinitron and local PowerShell output.

- Recovery BW-DOS boot and firmware update 0.3.9 to 0.4.1 reported successful. PICOHD boot demonstrated; D1 free sectors 64873, D2 DEV 65377 and D3 MUSIC 65487 match original v001 record. MIDIPICO launched from D2 TOOLS and reached DONE for SCALE.MID.
- Blue player test image shows CHORDS.MID playing; operator approved appearance. Blue player source/binary supplied separately, not tracked by this checkpoint.
- IMPORT2/EXPORT2 activity-bar test builds supplied separately; physical test pending. No source or binary publication in this checkpoint.
- DOSDRIVE 2 TOOLS reported working. BW-DOS uses a single designated DOS drive/directory, not an additive PATH; global standard DOS command access needs verification. Permanent STARTUP.BAT change proposed, not confirmed installed. Preserve D1 protection and D2-D4 contents. No disk image changed by this commit.
- MIDIMON 0.2 running on 0.4.2: flags 09, no dropped/malformed events, two channel 1 release events displayed. Basic receive confirmed. No simultaneous playback, recording or THRU claimed for 0.4.2.
- PIANO.XEX mocked Atari tests passed, V0.4.3 build linked 87/87 and picotool verified image. Package hash, firmware-side tests and physical SC-55 output pending.

The original Atari-XE-Midi-Player repository stays frozen. Actual local firmware packages, live PICOHD.IMG, separately delivered utility builds and photos are not included in this documentation-only checkpoint.


## Evening checkpoint — 13 December 2026

- V0.4.4 package generation and both SHA256 values were reported by the operator and recorded in its manifest. PIANO.XEX works on hardware; AXIOM.XEX initially reported an SIO protocol error, with installed firmware version suspected. Do not mark AXIOM hardware commissioning complete without explicit confirmation.
- V0.4.5 source checkpoint feb9201 adds single-take RAM record/playback. V0.4.6 source checkpoint 2383f92 adds MMC command 03 loop toggle (operator captured 04 F0 7F 7F / 07 06 03 F7), SD MIDI file browsing, Open, Save New and confirmed Overwrite. The user requested local build instructions; no V0.4.6 compilation, packaging, installation or physical file-operation results have been supplied here.
- Next session: run Studio regression tests, build/verify V0.4.6 and AXSTUDIO.XEX, confirm installed version and use disposable MIDI files to test record/stop/play, loop, open, new save and overwrite before working on overdubbing. Preserve the known-working firmware and SD backup.
- [Milestone gallery](milestone-gallery.md) includes three authentic photograph previews. Seven original photos are in a separate archive, not yet committed in full resolution. No changes to firmware, binaries or disk images in this checkpoint.
