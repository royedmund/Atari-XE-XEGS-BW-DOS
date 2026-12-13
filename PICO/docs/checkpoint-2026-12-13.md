# Hardware and build checkpoint — 13 December 2026

Operator evidence from real Atari XEGS / Sony Trinitron and local PowerShell output.

- Recovery BW-DOS boot and firmware update 0.3.9 to 0.4.1 reported successful. PICOHD boot demonstrated; D1 free sectors 64873, D2 DEV 65377 and D3 MUSIC 65487 match original v001 record. MIDIPICO launched from D2 TOOLS and reached DONE for SCALE.MID.
- Blue player test image shows CHORDS.MID playing; operator approved appearance. Blue player source/binary supplied separately, not tracked by this checkpoint.
- IMPORT2/EXPORT2 activity-bar test builds supplied separately; physical test pending. No source or binary publication in this checkpoint.
- DOSDRIVE 2 TOOLS reported working. BW-DOS uses a single designated DOS drive/directory, not an additive PATH; global standard DOS command access needs verification. Permanent STARTUP.BAT change proposed, not confirmed installed. Preserve D1 protection and D2-D4 contents. No disk image changed by this commit.
- MIDIMON 0.2 running on 0.4.2: flags 09, no dropped/malformed events, two channel 1 release events displayed. Basic receive confirmed. No simultaneous playback, recording or THRU claimed for 0.4.2.
- PIANO.XEX mocked Atari tests passed, V0.4.3 build linked 87/87 and picotool verified image. Package hash, firmware-side tests and physical SC-55 output pending.

The original Atari-XE-Midi-Player repository stays frozen. Actual local firmware packages, live PICOHD.IMG, separately delivered utility builds and photos are not included in this documentation-only checkpoint.
