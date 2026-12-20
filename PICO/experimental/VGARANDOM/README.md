# VGA music global random play — Pico 2 W 0.7.30 trial

[Build and download the matched firmware and both Atari clients](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/vga-random.yml).

VGAMUSIC.COM and VGAMULTI.COM now use the same Pico-driven random selector.
Press R to enable Random, even from the folder browser, and P or Return to
begin. At the end of each track the Pico searches the physical SD card's
MIDI directory, chooses a nonempty folder at random and then chooses a
random MIDI file in that folder. Root-level tracks and nested folders
are included; hidden/system entries and non-MIDI files are ignored.
Random playback continues until Space stops it (Loop is not required).
A folder can be picked again, but the immediately preceding file is
excluded when any other candidate exists. A collection with one file
repeats that file.

Turn R off to resume ordinary sequential playback in the current folder.
Loop still controls wrapping in sequential mode. With error skip enabled,
unreadable or invalid songs wait five seconds and another random selection
is attempted, stopping after eight consecutive failed starts. Space cancels
a pending search. If the collection has no MIDI files, the console reports
NO MIDI FILES rather than looping indefinitely.

## Implementation

The Pico uses bounded, incremental, folder-weighted reservoir sampling:
each visited nonempty directory is eligible, then each eligible MIDI file
within it. There is no song index loaded into Atari RAM, no additional MIDI
processing on the Atari, and no SD writes. D/6 starts and polls short
directory batches while stopped; the 24-byte VU16 meter protocol is unchanged.
The chosen folder is displayed on VGA. Even a track beyond the ordinary
64-entry browser window is made visible and selectable in its snapshot.
The random walk supports up to 11 nested folder levels under MIDI and
directory paths up to 511 bytes; it skips inaccessible/deeper entries.
The ordinary manual browser still has its original one-level navigation;
F/U from a nested random selection returns to the MIDI root.
The scan runs again for every random choice, so a large SD library may
show RANDOM: SEARCHING MIDI FOLDERS for a short while. No permanent index
or full no-repeat history is maintained.

The VGAMULTI Yamaha/SC-55/RD-6 routing policies, VGA white-on-blue status
and shared VT100 font, and composite 16-channel VU meters are unchanged.
The previous 0.7.29 and earlier clients remain separately buildable.

## Installation

Back up the SD card and PICOHD.IMG. With the compatible A/B firmware
updater, place the included ATARISIO.UPD on the physical SD card's UPDATE
folder. Copy both new COM files to D2:>MUSIC (replace the previous versions).
Run PICOUPD, verify the new version and disk access, and run either player.
The new executables require the matched 0.7.30 firmware; they negotiate a
new VGA launch capability rather than silently using local shuffle.
Test R from the root and from a folder, confirm several consecutive
tracks from different folders, turn R off, and test Space during search.
For VGAMULTI use the [existing routing and wiring](../VGAMULTI/README.md).

Automated tests exercise both actual 6502 binaries in PAL and NTSC,
nested and empty folders, root tracks, cancellation, error skip,
sequential playback, and the real Pico directory sampler with mocked
FatFs. Real hardware and SD-card performance remain to be verified.
