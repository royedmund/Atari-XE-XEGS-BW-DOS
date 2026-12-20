# VGAMULTI SC-55 automatic setup — Pico 2 W 0.7.31 trial

[Build and download the matched firmware](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/vga-sc55.yml).

Launching VGAMULTI now requests the two Roland GS parameter writes that
were previously performed manually on the SC-55 front panel. The Pico USB
worker transmits the messages on the existing shared MIDI cable. It waits
for the MIDI adapter to be ready, sends each DT1 message with a 40 ms
post-message delay and permits routed playback only after transmission.
The setup is sent once per launch and reapplied after USB re-enumeration
within the session. It is not sent by VGAMUSIC, old MULTI or TERM80.

| SC-55 part | Exact MIDI SysEx bytes (hex) |
| --- | --- |
| 1 — receive channel OFF | `F0 41 10 42 12 40 11 02 10 1D F7` |
| 10 — receive channel OFF | `F0 41 10 42 12 40 10 02 10 1E F7` |

The [Roland SC-55 Owner's Manual](https://cdn.roland.com/assets/media/pdf/SC-55_OM.pdf)
MIDI implementation (pp. 77–79) specifies GS model 42h, DT1 12h,
part blocks 1 and 0, parameter 40 1n 02 and OFF value 10h. The device
ID is the factory default 17 (wire value 10h), and Rx SysEx must be enabled.
Only the two receive-channel assignments are changed; no GM/GS reset is
sent and song SysEx remains suppressed in MULTI. Other SC-55 parts and
settings are untouched. The settings are not automatically restored on
exit: before standalone SC-55 playback restore parts 1 and 10 to MIDI
channels 1 and 10, respectively, if required.

## Routing retained

| Physical DIN channel | Module |
| --- | --- |
| 1 | Yamaha EMT-10 — eligible piano parts in default Piano mode |
| 10 | Behringer RD-6 — GM percussion mapping |
| 2–9 and 11–16 | Roland SC-55 — remaining melodic assignments |

The Yamaha is still single-part. On launch (and when T resets the
routes), MIDI file source channel 1 is marked EMT*: only that source
can claim the Yamaha. In the default Piano mode, supported GM piano
patches map to EMT-10 voices; an unsupported source-1 patch falls back
to SC-55 without handing the Yamaha to another source. Select E to
change source policies, including another EMT* preference or AUTO. 
Channel 10 mute, All 12 Yamaha mode and manual routing remain available. Set Yamaha to
channel 1 (Omni OFF), RD-6 to channel 10 and use the
[existing three-module wiring](../../docs/multi-jukebox.md). The setup
does not change Yamaha or RD-6 settings.

The VGA top status bar displays SC-55 CH 1/10: PENDING or SENDING while
waiting/transmitting, SC-55 CH 1/10 OFF: SENT after both writes, or
SC-55 SETUP FAILED on a failed USB transmission. SENT states only that
the USB MIDI transport accepted the writes, not that the downstream
SC-55 acknowledged them (MIDI return is disconnected). Check the
SC-55 display on actual hardware. If setup fails, stop and replug the
USB MIDI adapter before retrying. VGAMULTI will not begin a track until
both writes are sent.

## Installation and test

Back up the SD card and PICOHD.IMG, install the 0.7.31 ATARISIO.UPD
via PICOUPD using the existing SD UPDATE folder and compatible A/B updater.
The 0.7.30 VGAMULTI.COM and VGAMUSIC.COM executables are byte-for-byte
unchanged and compatible; the kit includes both.

With the SC-55 receiving SysEx and its Device ID set to 17, launch
VGAMULTI and inspect the top status. On the SC-55, switch ALL off and
select parts 1 and 10 individually; both should show MIDI CH OFF.
Play a test file containing piano and drums, checking the EMT-10 channel
1 and RD-6 channel 10 outputs separately. Exit and relaunch; both writes
should be sent again. Test a cold USB connection and ordinary VGAMUSIC
launch. Automated tests check exact USB packets, checksums, spacing,
failure and reconnect handling, launch-scoped state and VGA status.
Physical SC-55 confirmation remains pending.
