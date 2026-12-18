# PICO MIDI Jukebox V1.0

## Default playback

The standard image installs this player in D2:>MUSIC. Launch JUKEBOX and press P. Firmware 0.7.13 tries the fast RAM path for small files and falls back to streaming validation. No recovery switch is needed.

`PLAYING *` indicates that the player ignored trailing bytes, accepted a missing end marker at a complete event boundary or dropped a damaged final channel event. The last case requires a prior valid channel event, a clear boundary and a time step of at most two seconds. Playback may be incomplete. Files remain unchanged. Unclear event boundaries, invalid track lengths and unclosed SysEx still fail. The offline checker remains strict. In the V peak reply, byte 5 (zero-based) uses bit 7 for recovery only during playback.

## General MIDI and playback timing

Install JUKEBOX.COM in D2:>MUSIC with firmware 0.7.14 for folders. Older firmware still supports the original root-only playlist. The General MIDI profile requires at least 0.7.9. Stop with SPACE and press **5** in JUKEBOX for General MIDI Level 1. Look for 5 GENERAL MIDI. Press **P** to play. The same target is **8** in MIDIDEV because IDs 5–7 are already assigned. Use a GM-capable sound source in GM mode. This manual profile describes the target. It sends no reset, leaves file events and the normal SysEx policy intact, and cannot turn a non-GM synth into a GM module. D controls channel 10 independently.

The Pico validates the song, merges tracks, calculates tempo changes, schedules USB events against absolute deadlines and supplies peaks and elapsed time. For simultaneous events 0.7.9 checks cancellation and USB connection without repeating the timer read or elapsed-time update. USB packets still go out in file order. The Atari assembles four channel heights in one register and writes only changed three-line meter segments.

### Commissioning and next experiments

Run RD6TEST.MID twice, with D on and off. Compare the 32 melody beats over 16 seconds, then repeat after opening and closing TELNET80. Use the same output device. The host regression uses simulated USB transfers and cannot measure real adapter jitter.

1. Measure lateness and USB transfer time on the Pico first. Return maximum lateness and a count of late events after stop, keeping diagnostics out of the playback loop.
2. If USB stalls dominate, trial bounded same-tick packet batches on tested adapters. Respect endpoint size, order, stop and SysEx boundaries. Retain single packets for incompatible adapters.
3. Combine meter peaks, elapsed time and progress in a versioned SIO reply to avoid the second metadata transaction. Keep legacy calls for existing clients.

## Elapsed time and track length

The row above the keys shows elapsed / total time in minutes and seconds and an outlined 20-step progress bar. Press P to load and play. Browsing alone leaves the times blank (shown as dashes) because the Pico calculates the duration when it parses the MIDI file, including tempo changes. Stop holds the last reading. Changing tracks or replaying clears the previous reading. S toggles automatic error skipping and its status now sits in the options row.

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
2. While stopped press 1 for Roland GAIA SH-01, 2 for Roland Sound Canvas SC-55, 3 for Yamaha FB-01, 4 for Yamaha EMT-10 or 5 for General MIDI. The four hardware tabs highlight the selected model. The banner shows the active profile, including General MIDI.
3. A highlighted tab or the General MIDI banner confirms that the selected configuration matches the Pico. It cannot prove which instrument is connected. Press P to play a suitable MIDI file. Space stops playback before changing profiles. Exit with ESC and reopen to check the Pico session retained the selection.
4. For a physical GAIA identity test, save any GAIA work first. In MIDIDEV.COM press RETURN with one target connected. Discovery replaces the GAIA cache and undo history. Exit with ESC and open JUKEBOX without pressing a number. ID MATCH followed by a hexadecimal address indicates a previously detected GAIA. The other four targets currently use manual selection.

CONFIG MISMATCH indicates an unexpected record or ID. PROFILE OFFLINE indicates that the profile call failed. Check firmware and use matching builds. Legacy playback remains available. OTHER DEVICE leaves the existing selection untouched. The banner is a snapshot, so press P again after stopping to refresh it.

Selection does not alter MIDI files, channel assignments, instrument patches or the player's SysEx policy. Existing MIDI files may contain program changes or resets. See the [profile API](midi-profiles.md).

## Screen

V1.0 uses 17 rows of 40-column ANTIC 2 text, with ANTIC F scanlines for spacing and continuous borders. The screen shows the series number 1.0. A RAM copy of the project MIDIMON font at $8800 adds rails, a play icon and fractional fill characters. The background and border use $82. Colours vary by video system and display.

Four double-width GTIA players at $7800–$7FFF draw 16 independent Note On velocity meters. Each channel has twelve segments with a one-line gap. The labels 1–9 and A–G represent channels 1–16. Only changed segments update. The Pico handles playback timing.

The track list shows six filenames per page, with a full inverse row and a > marker. N and B move across pages. The selected row scrolls a 14-character window across a cached uppercase label without extra SIO requests. Names longer than 32 bytes show the first 19 and last 10 separated by three dots. Use FAT32 with short aliases. Copy long .mid and .midi filenames directly to the card while powered off. Selection still uses the original directory index. The status row shows the selected track number, library count and elapsed / total time. WAIT 5S temporarily replaces the timer during error recovery.

Launch from the normal DOS screen. JUKEBOX returns immediately if player/missile DMA is already active. On exit it disables players, resets write-only sprite registers to inactive defaults and restores the saved OS display, colour and priority shadows.

## Controls

| Key | Action |
| --- | --- |
| 1–5 | Select a profile while stopped |
| P | Play selected track from the beginning; automatically advance. In the folder list, open the selected folder. |
| RETURN | Open selected folder (folder list only) |
| F | Switch between tracks and folders (while stopped) |
| U | Go up one folder (while stopped) |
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
not alphabetical order. Directory refresh occurs on launch and after entering or leaving a folder. Shuffle and loop apply only to the tracks in the current directory; they never select folders.

## Library

The existing native player reads the SD FAT32 **/MIDI** directory.
This is the music folder for direct playback, not the BW-DOS D3:
MUSIC partition inside PICOHD.IMG. Use the Windows PicoSIO File
Manager MIDI area to populate it. JUKEBOX 1.0, paired with Pico 2 W firmware 0.7.14, can browse
subfolders. For example:

```text
/MIDI/
  ACMSDEMO.MID
  The Cure/
    SONG1.MID
    Live/
      SONG2.MID
  The Stranglers/
    SONG3.MID
```

On the Atari, stop with Space, press F, use N/B to highlight the
folder, then P (or Return) to open it. The track-list header displays
T and the current folder; F marks the folder list. Press F again to
see subfolders, or U to move up. Folder changes reset the selection
to the first track and preserve the random/loop/skip settings. Empty
folders remain navigable. Copy subfolders and long filenames directly
to the FAT32 card while powered off; the Windows file manager's MIDI
upload interface is still root-only.

Each current directory has separate limits of 64 playable tracks and
64 visible subfolders, and at most 1024 scanned entries. Up to eight
folder levels below /MIDI are supported. Folder names and track names
use the long-name display and short aliases for safe lookup. Hidden
and system entries are excluded. No recursive playlist or SD writes
are performed.
Firmware 0.7.13 keeps the old RAM path for compatible files up to 64 KiB.
For larger or extended files, core 0 validates the entire song, rewinds and
queues timed events from the SD card. Core 1 handles USB playback. Keep
the card inserted. A long song can take longer to start. The existing
MM:SS fields stop at 99:59 while playback continues.

The streaming reader supports MThd/MTrk files with up to 128 tracks,
formats 0 and 1, sequential format 2 patterns, PPQN and SMPTE timing.
The optional Windows 1.3 Wi-Fi client accepts 8.3 .MID uploads up to
8,388,480 bytes. Copy larger files directly to /MIDI on the FAT32 card.
The [GM/GS SysEx policy](smf-058.md) remains in effect. A device-specific
song can sound different on other modules. AXIOM editing limits remain separate.

V0.6 enables skip by default. FILE ERR, SIZE ERR or SMF ERR and the numeric code remain visible on the highlighted failing track for five seconds (WAIT 5S) before advancing within the playlist, respecting loop and shuffle. S disables skipping; Space cancels, N/B advance manually and Escape exits during the wait. USB ERR and SIO ERR still stop immediately. One full consecutive failed pass stops even in loop mode; USB and SIO errors always stop.
Next/Previous and Play permit manual recovery. Error 03 means invalid or unsupported MIDI data.
Error 02 means an empty or unaddressable file. Run
`python PICO/tools/check_midi.py <file-or-directory>` for a host check.
A + after the
count indicates a truncated song or folder listing. No recursive scan, unlimited library, MIDI file editing or filesystem writes.

## Build

From repository root:

    python PICO/tools/build_jukebox.py build/ATARI/JUKEBOX.COM

Optional instruction-level tests (mocked SIO, no physical USB):

    python -m pip install py65
    python PICO/tests/test_jukebox.py
    python PICO/tests/test_jukebox_folders.py

The CI workflow publishes JUKEBOX.COM and RD6TEST.MID in the JUKEBOX-COM artifact.
Use the full Pico 2 W build for the matching ATARISIO.UPD.

## Protocol and safety

MIDI device $6D, unit 1, standard read DCB:
D directory snapshot (40 bytes, AUX1=0 refresh/status, 1–64 entry);
N select snapshot entry (8-byte PLAY, AUX1=1–64);
AUX2=0 preserves the original /MIDI-only protocol (including AXIOM).
For JUKEBOX 1.0, D AUX2=1 resets to /MIDI; 2 reads the song snapshot;
3 reads the folder snapshot; 4 enters the folder indexed by AUX1;
5 moves to the parent (AUX1=0). Status/navigation replies contain the
current folder label and count; byte 7 bit 0 means truncation, bit 1
means a parent exists. N AUX2=1 selects only a song in the active
browser snapshot. New browse/select calls cannot address a legacy
snapshot and legacy calls cannot address a nested snapshot. The
application probes the new protocol and falls back to root-only mode
on older firmware.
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
Also test a folder containing a nested folder, a folder with no songs,
identical filenames in different folders, and returning to /MIDI.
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
