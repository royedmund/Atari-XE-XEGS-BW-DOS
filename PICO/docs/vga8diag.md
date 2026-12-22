# VGA8DIAG 1.2 for Pico 2 W VGA 0.7.42

Copy VGA8DIAG.COM to D2:>COMMS. Exit WIFISYNC and stop playback. Run VGA8DIAG from BW-DOS. Photograph the Atari results before pressing SELECT or any key. No flash, network configuration or disk writes are requested. Existing VGA8.COM stays in place.

The SIO column is the Atari OS status in hex. 01 means transport success. OK also requires a valid reply header for reads. A blank row was skipped. The final hex bytes show firmware (00 07 2A is 0.7.42), RT1 flags (01 MIDI, 02 display or Wi-Fi, 04 maintenance) and WF1 mode (56 for VGA). A busy result stops the test. Close the other session and rerun.

The Atari uses the existing PICO Bus bindings. ID ($49, 8 bytes) and RT1 discovery ($73, 40 bytes) gate WF1 ($71, 48 bytes) command 30 and alternating-tag status polls every 30 frames. On a failed start or poll it issues WF1 close 2 and diagnostic 14, copying any valid D1 and PRE rows before testing GFX1. Those rows can reflect a previous attempt if the new request never reached the disk check.

GFX1 ($74, 12 bytes) probes, then opens only if idle. Two $75 op 7 writes each contain 84 bytes for a 240-line band of white, yellow, cyan, green, magenta, red, blue and black. A successful fallback means the direct path accepted the requests. Only the monitor confirms visible output. A failed open can reflect an ownership conflict or video startup failure. The application polls GFX1 every 30 frames and closes with op 2. On lost communication the firmware leases expire after 3 seconds for WF1 or 120 seconds for GFX1. Wait for expiry before retrying.

The PICO tools folder includes the generator and py65 tests. Run python build_vga8diag.py then python test_vga8diag.py there. Tests cover normal start, direct fallback, occupied session, older firmware, lost poll and failed GFX open with mocked SIO. The earlier 1.1 normal path passed on the XEGS with firmware 0.7.41. Version 0.7.42 still needs hardware testing. Both WF1 replies returned 56 hex and all eight colour bars appeared in order. This run did not exercise the fallback.

On firmware 0.7.42 the D1 line includes the last VGA start result. V00 means no recorded failure, V01 already active, V02 clock below 50.35 MHz, V03 PIO state machines unavailable, V04 DMA allocation failed, V05 sync program unavailable, V06 RGB program unavailable. V1A, V1B, V1C, V1E and V1F indicate a conflicting GPIO function on GP10, GP11, GP12, GP14 or GP15 respectively. A request rejected before the driver runs can leave an earlier code. The display resets this value on successful startup.
