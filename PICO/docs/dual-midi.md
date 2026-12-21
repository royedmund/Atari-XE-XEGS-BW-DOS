# Dual-display MIDI hardware trial

For the Atari XEGS with BW-DOS and the Pico 2 W VGA **0.7.41** build with GAIA Studio, USB MIDI, GFX1 text and MUS1 enabled. The standard non-VGA build and older VGA builds are unsuitable. This package contains applications only. It does not update the firmware or disk image.

## Install and roll back

1. Keep copies of the two old COM files on your PC. Extract the two new COM files and copy them to D2:>MUSIC with the usual file manager. Use WIFISYNC only when READY. Finish the transfer and exit sync before starting MIDI.
2. Connect both displays. Use one instrument at a time for the initial test. Run MIDISYN or MIDIDRUM from D2:>MUSIC. Watch composite during startup and if VGA goes blank.
3. ESC returns to BW-DOS. On a drum service error use SELECT. Restore the original two files to roll back. The only application files written during use are confirmed backups on D4. Copy any existing backups elsewhere first.

## MIDISYN 1.1 — Roland GAIA SH-01

Connect adapter OUT to GAIA IN and GAIA OUT to adapter IN. Allow System Exclusive reception and start on a synth patch. The application reads the temporary patch. Play the GAIA keys to hear edits.

- Confirm the patch name, then press 1, 2 or 3 to change tone. Use minus and equals to move. Use the Atari less-than and greater-than keys to decrement and increment. The selected row is blue. The waveform is 0–6. Other values are 0–127.
- First test with cutoff below 127. Increase it once and check the readback, then U to undo. R restores the captured control values. ESC leaves temporary edits in place. No command writes a permanent user bank.
- Composite shows filter and amplifier envelopes. K switches to the 61-key reference diagram and back. The diagram is static. RETURN recaptures the patch when clean. After a panel change, recapture before editing. If an edit is uncertain, check the instrument before retrying.
- B then Y overwrites D4:GAIA.BAK and verifies it. L then Y reapplies its 39 controls to temporary memory for a matching patch name. Other keys cancel. This is a control snapshot, not a full patch archive. Restoring involves separate verified writes and can partially complete if interrupted.
- Each tone exposes wave, filter cutoff and resonance, amp level, LFO rate and two ADSR envelopes. Effects, arpeggiator, bank browsing, live incoming key tracking and automatic panel following are outside this build.

## MIDIDRUM 2.2 — Behringer RD-6

Connect adapter OUT to RD-6 IN, set receive channel 10 and stop the internal sequencer. Isolate any other channel 10 receivers. Connect the RD-6 audio output for listening.

- Press N four times from STRAIGHT to select VOICE CHECK. P plays one bar with each voice in turn. The expected notes are 36, 40, 45, 50, 39, 51, 46 and 42. L loops and X stops. Composite bars show sequenced velocity, not measured audio. Fast hits can fall between polls.
- Up or minus selects the previous voice. Down or equals selects the next. Left or plus selects the previous step. Right or asterisk selects the next. W/S and A/D also work. SPACE cycles rest, soft, normal and accent (0/55/92/120). M mutes, T solos, and a mute takes precedence. Use < to slow down and > or Shift+= to speed up (60–180 BPM, including 128) and G for swing (50/56/60/66%). Changes made while playing are staged. Press X then P or L to apply.
- N replaces the grid with the next preset. F replaces it with the first preset and plays all five in sequence, including VOICE CHECK. There is a transfer pause between patterns. Save edits before either command.
- While stopped, B saves the grid, tempo, swing and preset index to D4:RD6.PAT. R reloads it and clears mute and solo. C clears the grid. Y confirms each action. Other keys cancel. The file has an RD61 header, 128 step-major velocities, three indices and an additive checksum. No RD-6 internal patterns are written.

## Communication and recovery

These are native clients using existing calls. See protocol-calls.md, media-sdk.md, vga-gfx.md and gaia-studio.md in the project. No BASIC dispatcher or wire format changed.

MIDISYN probes idle GFX1 before issuing GSH $6C capability 14, identity 1, capture 6, optional repair 11 and cached reads 7–10. It polls operation 0 for completion and checks the returned operation, length and capture coverage. Temporary edits use the existing restricted native edit operations $20–$46, undo 12 and revert 13. The Pico handles Roland messages, checksums and verification. Firmware 0.7.41 closes GFX1 on GSH and disk traffic. Expect a brief loss of VGA sync during these operations. The Atari reopens GFX1 and repaints the editor afterwards. Field moves update two rows. An idle probe keeps the display alive. On a timeout inspect composite, then retry a read. Never blindly repeat a write.

MIDIDRUM probes idle MUS1 and GFX1, opens both, then uses absolute GFX1 text rows. Play submits six 128-byte MUS1 pages with a fresh generation before arming playback. The Pico clocks events. Status byte 10 gives processed slots. The Atari maps each eight slots to a step and uses a snapshot of the uploaded velocities for its meters. X requests cancellation. Wait for STOPPED before disk access. The client releases both services before CIO disk transfers and reacquires them afterwards. ESC closes the owned services and restores OS video. After reset let stale leases expire or restart the Pico before retrying.

## Verification

From the VGA test branch, run python PICO/tools/build_media.py and python PICO/atari/media/test_media.py with py65 installed. Tests use simulated SIO and CIO. Physical MIDI response, VGA resynchronisation, keyboard handling and BW-DOS file access still need bench testing.
