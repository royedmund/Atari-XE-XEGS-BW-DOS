# PICO MIDI Jukebox V0.2

Native Atari XL/XE/XEGS application for the existing V0.5.6 Pico 2
SD player and USB-MIDI host. No changes to the firmware, PICOHD images,
serial terminal, original MIDIPICO player, or AXIOM Studio.

## Screen

40 columns by 24 rows, ANTIC 2 (GRAPHICS 0), using the standard
XL/XE/XEGS ROM 8x8 character set. V0.2 replaces the V0.1 3x5 custom
font after real-hardware feedback. Blue background and matching blue
border ($94), bright text luminance ($0E). The left-hand panel uses
sixteen eight-cell velocity meters, one for each GM MIDI channel
(1–9, A–G = 10–16). Solid inverse-space bars rise on actual Note On
activity and decay when activity subsides. The meters share the text
colour; per-bar colours are not available in this native text mode.
This is interval peak MIDI velocity, not PCM audio amplitude or a
polyphonic note-held meter. The right-hand sixteen-row list uses
inverse video and a > marker for the selected/current track.
The page follows selection; filenames are shown in upper case,
truncated to 20 display characters. Controls remain at the bottom.

## Controls

| Key | Action |
| --- | --- |
| P | Play selected track from the beginning; automatically advance |
| SPACE | Stop, clear automatic advance |
| N | Next (wrap manually); play it if playback was active |
| B | Previous (wrap manually); play it if playback was active |
| R | Toggle random playlist order |
| L | Toggle repeat entire playlist |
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
a failed load/play stops automatic advance with an error code.
Next/Previous and Play permit manual recovery. A + after the
library count indicates a truncated listing. No recursive scan,
unlimited library, MIDI file editing or filesystem writes.

## Build

From repository root:

    python PICO/tools/build_jukebox.py build/ATARI/JUKEBOX.XEX

Optional instruction-level tests (mocked SIO, no physical USB):

    python -m pip install py65
    python PICO/tests/test_jukebox.py

The branch CI workflow builds the XEX and publishes JUKEBOX-XEX
on a successful run. Use the established PC transfer/IMPORT2
workflow to install JUKEBOX.XEX in a writable Atari tools directory.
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
V0.2 display and playback validation on the physical Atari is pending.
