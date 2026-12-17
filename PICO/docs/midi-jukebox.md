# PICO MIDI Jukebox V0.9.2

## General MIDI and playback timing

Install firmware 0.7.9, then replace JUKEBOX.COM and MIDIDEV.COM in D2:>MUSIC. Stop with SPACE and press **5** in JUKEBOX for General MIDI Level 1. Look for GENERAL MIDI / GM1 / MANUAL OK. Press **P** to play. The same target is **8** in MIDIDEV because IDs 5–7 are already assigned. Use a GM-capable sound source in GM mode. This manual profile describes the target. It sends no reset, leaves file events and the normal SysEx policy intact, and cannot turn a non-GM synth into a GM module. D controls channel 10 independently.

The Pico preloads and validates the song, merges tracks, calculates tempo changes, schedules USB events against absolute deadlines and supplies peaks and elapsed time. For simultaneous events 0.7.9 checks cancellation and USB connection without repeating the timer read or elapsed-time update. USB packets still go out in file order. The Atari assembles four channel heights in one register and writes only changed eight-scanline meter cells.

### Commissioning and next experiments

Run RD6TEST.MID twice, with D on and off. Compare the 32 melody beats over 16 seconds, then repeat after opening and closing TELNET80. Use the same output device. The host regression uses simulated USB transfers and cannot measure real adapter jitter.

1. Measure lateness and USB transfer time on the Pico first. Return maximum lateness and a count of late events after stop, keeping diagnostics out of the playback loop.
2. If USB stalls dominate, trial bounded same-tick packet batches on tested adapters. Respect endpoint size, order, stop and SysEx boundaries. Retain single packets for incompatible adapters.
3. Combine meter peaks, elapsed time and progress in a versioned SIO reply to avoid the second metadata transaction. Keep legacy calls for existing clients.

## Elapsed time and track length

The row above the keys shows elapsed / total time in minutes and seconds and a 20-step PICO UI bar with a solid inverse-space fill. Press P to load and play. Browsing alone leaves the times blank (shown as dashes) because the Pico calculates the duration when it parses the MIDI file, including tempo changes. Stop holds the last reading. Changing tracks or replaying clears the previous reading. S toggles automatic error skipping and its status now sits beside the key legend.

The Atari reads the existing 40-byte META response (command $4D, AUX1=1, AUX2=0) at start, roughly twice per second during playback and on completion. Bytes 4–13 contain two ASCII times, byte 14 is the completed fraction scaled to 20 and byte 15 echoes the requested channel. The separate reply buffer preserves the current meter snapshot. A failed or invalid timing response disables timing for that track and leaves playback available.

Install JUKEBOX.COM in D2:>MUSIC on v003. The existing tracker-enabled Pico 2 firmware 0.6.7 and 0.6.8 support this display. No firmware update is needed.

## Optional RD-6 channel 10 playback

Use the matching firmware and Atari suite. Connect the Pico USB-MIDI adapter DIN OUT to RD-6 MIDI IN. Set the RD-6 OUT/THRU to THRU and connect it to the Roland or Yamaha MIDI IN. Set RD-6 receive to channel 10 and stop the internal pattern. Monitor both audio outputs. See [Behringer's guide](https://mediadl.musictribe.com/media/PLM/data/docs/RD-6/RD-6_QSG_WW.pdf).

Press Space to stop, D to change the setting and P to play. ON is the default on launch and passes the original song. OFF suppresses channel 10 voice messages across all tracks before USB output and meter updates. The setting survives next, shuffle, loop and automatic advance within this run. Older firmware can still play normally. If the muted request fails, playback stops and a warning appears.

THRU copies the stream. Disable channel 10 reception on the downstream device where possible to avoid doubling. A single THRU connection cannot mute the RD-6 alone and keep channel 10 audible downstream. Files with melody on channel 10 lose that part when OFF. Drums on other channels are unaffected. This does not start patterns, translate note maps, change SysEx handling or suppress all-channel stop cleanup.

Copy RD6TEST.MID to /MIDI on SD. Select it with N or B. Listen for 32 melody notes on channel 1 and alternating notes 36 and 38 on channel 10. Compare both settings. The melody should last 16 seconds either way. The channel 10 meter (A) should be silent in OFF mode. The test contains no patch changes or SysEx.

## Test the shared MIDI device configuration

Use Pico 2 W firmware 0.7.9 and the matching Atari suite. The [JSON files](../devices) are compiled into the build. JUKEBOX compares all 58 bytes of the shared profile record with the Pico reply at launch, after choosing a profile and on manual Play. No extra traffic occurs in the playback meter loop.

1. Start JUKEBOX.COM. Even an empty /MIDI directory allows selection.
2. While stopped press 1 for Roland GAIA SH-01, 2 for Roland Sound Canvas SC-55, 3 for Yamaha FB-01 4 for Yamaha EMT-10 or 5 for General MIDI. The second line shows the choices and the third shows the model, SysEx family and result.
3. MANUAL OK confirms the selected configuration matches the Pico. It cannot prove which instrument is connected. Press P to play a suitable MIDI file. Space stops playback before changing profiles. Exit with ESC and reopen to check the Pico session retained the selection.
4. For a physical GAIA identity test, save any GAIA work first. In MIDIDEV.COM press RETURN with one target connected. Discovery replaces the GAIA cache and undo history. Exit with ESC and open JUKEBOX without pressing a number. ID MATCH followed by a hexadecimal address indicates a previously detected GAIA. The other four targets currently use manual selection.

CONFIG MISMATCH indicates an unexpected record or ID. PROFILE OFFLINE indicates that the profile call failed. Check firmware and use matching builds. Legacy playback remains available. OTHER DEVICE leaves the existing selection untouched. The banner is a snapshot, so press P again after stopping to refresh it.

Selection does not alter MIDI files, channel assignments, instrument patches or the player's SysEx policy. Existing MIDI files may contain program changes or resets. See the [profile API](midi-profiles.md).

## Screen

40 columns by 24 rows, ANTIC 2 (GRAPHICS 0), using the standard
XL/XE/XEGS ROM 8x8 character set. V0.2 replaces the V0.1 3x5 custom
font after real-hardware feedback. Blue background and matching blue
border ($94), bright text luminance ($0E). The left-hand panel uses
sixteen eight-cell velocity meters, one for each GM MIDI channel
(1–9, A–G = 10–16). V0.3 adds four GTIA double-width players with independent colours
(green, yellow, orange and purple; actual hue varies by PAL/NTSC).
Each player carries four independent bars, alternating bits for gaps.
Single-line player DMA at $7800–$7FFF overlays only the left meter
area; the entire text display remains ANTIC 2 and uses the ROM font.
Bars rise on actual Note On activity and decay when activity subsides.
PMG is disabled and saved OS display/colour/priority shadows restored
on exit. Launch from the ordinary DOS text screen; if player/missile
DMA is already active the program returns without taking over the display.
Write-only GTIA registers are reset to inactive defaults, not restored
to an unknown prior sprite configuration.
This is interval peak MIDI velocity, not PCM audio amplitude or a
polyphonic note-held meter. The right-hand sixteen-row list uses
inverse video and a > marker for the selected/current track.
The page follows selection; filenames are shown in upper case,
truncated to 20 display characters. Controls remain at the bottom.

## Controls

| Key | Action |
| --- | --- |
| 1–5 | Select a profile while stopped |
| P | Play selected track from the beginning; automatically advance |
| SPACE | Stop, clear automatic advance |
| N | Next (wrap manually); play it if playback was active |
| B | Previous (wrap manually); play it if playback was active |
| R | Toggle random playlist order |
| L | Toggle repeat entire playlist |
| S | Toggle skip incompatible files (default ON) |
| ESC | Stop and restore Atari display |

Random mode keeps the selected track first, shuffles the remaining
tracks once using POKEY RANDOM, and does not repeat a track within
that pass. Previous follows the shuffled order. Loop repeats the
same order; toggling random off/on creates another shuffle. Next
and Previous select without starting when stopped. At the end of
the playlist, Play restarts the selected last track; Next wraps to
the first track. The browser snapshot follows FAT directory order,
not alphabetical order. Directory refresh occurs on launch.

## Library

The existing native player reads the SD FAT32 **/MIDI** directory.
This is the music folder for direct playback, not the BW-DOS D3:
MUSIC partition inside PICOHD.IMG. Use the Windows PicoSIO File
Manager MIDI area to populate it. Existing firmware limits the
snapshot to 64 playable entries, scans at most 1024 entries, and
has a 64 KiB per-file SMF limit. Only supported SMF files play;
V0.6 enables skip by default. FILE ERR, SIZE ERR or SMF ERR and the numeric code remain visible on the highlighted failing track for five seconds (WAIT 5S) before advancing within the playlist, respecting loop and shuffle. S disables skipping; Space cancels, N/B advance manually and Escape exits during the wait. USB ERR and SIO ERR still stop immediately. One full consecutive failed pass stops even in loop mode; USB and SIO errors always stop.
Next/Previous and Play permit manual recovery. Error 03 means the
firmware's SMF validator rejected the file (format 2, SMPTE timing,
more than 32 tracks, malformed events/chunks or duration over
20 minutes; V0.5.7 and older also reject SysEx). Firmware V0.5.8
accepts validated complete SysEx with the [GM/GS policy](smf-058.md). Error 02 means empty or larger than 64 KiB. Use the
read-only `python PICO/tools/check_midi.py <file-or-directory>` tool
for a host-side diagnostic; it mirrors V0.5.8 rules (use --legacy for V0.5.7). A + after the
library count indicates a truncated listing. No recursive scan,
unlimited library, MIDI file editing or filesystem writes.

## Build

From repository root:

    python PICO/tools/build_jukebox.py build/ATARI/JUKEBOX.COM

Optional instruction-level tests (mocked SIO, no physical USB):

    python -m pip install py65
    python PICO/tests/test_jukebox.py

The CI workflow publishes JUKEBOX.COM and RD6TEST.MID in the JUKEBOX-COM artifact.
No new ATARISIO.UPD or firmware installation is required.

## Protocol and safety

MIDI device $6D, unit 1, standard read DCB:
D directory snapshot (40 bytes, AUX1=0 refresh, 1–64 entry);
N select snapshot entry (8-byte PLAY, AUX1=1–64);
P start loaded song, X stop (8-byte PLAY);
V interval peak monitor (56-byte TRK!, AUX=0), including USB
state and 16 note/velocity/sequence triples. The client validates
SIO completion and reply magic. It waits for a non-playing USB
state before selecting and for the LOADED state before starting.
The Pico schedules MIDI independently of Atari screen drawing.
No polling or rendering on the USB core.

Do not run concurrent playback or file-transfer utilities.
The application refuses an already-active player on launch.
A communication failure attempts X stop and reports SIO ERR;
if the stop command cannot reach the Pico, sound may continue
until the firmware finishes playback or the hardware is stopped.
The fixed load regions are consistent with existing BW tools
but must be checked on the target 64K XEGS and DOS configuration.

## Commissioning

Source candidate: test in Altirra with mocked transport or on the
existing physical Pico/SC-55 setup. Verify three short supported
MIDI tracks, all controls, end-of-list stopping, repeat, shuffled
order, page highlighting, bar activity, and exit/display restore.
Confirm no stuck notes, no unexpected disk writes, and no impact
on previous utilities. Test more than 16 tracks for scrolling,
an empty library, a malformed MIDI file, and disconnected USB.
V0.1 was reported working on real hardware on 15 December 2026.
V0.2 confirmed on real XEGS on 15 December 2026: ROM font and blue
screen, 43 entries, CANYON.MID playing with meters, BOHEMFX.MID
showing error 03. Exact cause of that file's rejection remains unknown
without the file. V0.3 coloured overlay is an instruction-tested candidate;
physical colour was subsequently confirmed in V0.5; timing and display restoration remain separate checks.

V0.4 keeps the V0.3 display and adds labelled errors and optional bounded skipping. Physical commissioning pending. It is protocol-compatible with V0.5.7; SysEx playback requires V0.5.8.

V0.5 colour diagnostic candidate (15 December 2026): operator reports V0.5.8 playback and other features excellent, but bars remain white. Root cause not yet verified on physical hardware. Reassert PCOLR0–3 and COLPM0–3 plus GPRIOR/PRIOR after each status poll, reset attract timer and colour masks while active, and restore prior colours/priority on exit. Four permanent colour samples below the channel labels use the same player DMA as the meters, without MIDI activity. Confirm V0.5 title and verify installed XEX byte-for-byte; report sample and moving-bar colours separately. This is not a GTIA raster emulator test; the instruction tests cover memory/register writes and samples, not actual composite output. No firmware changes.

V0.6 adds a nonblocking error delay using the OS RTCLOK VBI counter (250 PAL or 300 NTSC ticks), including counter wrap; the V0.5 palette diagnostic remains unchanged. Automated instruction tests mock the VBI clock and SIO, so wall-clock timing and colours still require target testing.

### Real-hardware colour milestone — 15 December 2026

Operator-supplied photograph PXL_20261215_045940698.webp shows PICO MIDI JUKEBOX V0.5 on the physical Atari XEGS, ZIGGY.MID selected as track 04, STATE: PLAYING 00, library count 43, multicoloured moving velocity bars and the four-colour reference strip, clear ROM text and a blue display. The V0.5 GTIA palette correction is confirmed visually; the exact reason for the earlier white-only bars is not proven. This photograph is evidence for V0.5, not a V0.6 five-second delay test or a V0.5.9 firmware hardware test. See [milestone gallery](milestone-gallery.md#jukebox-v05--colour-visualiser).
