# MIDI JUKEBOX 2.3

Pair with [Pico 2 W firmware 0.7.18](release-0718.md). Run `D2:>MUSIC>JUKEBOX`. Keep the MIDI library on the physical SD card. Examples include `/MIDI/A/midifile.mid` and `/MIDI/The Cars/a song.mid`.

Hidden/system
items are ignored. .MID and .MIDI are case insensitive. The root opens
in folder view when it has folders and no tracks. Otherwise F shows
folders. Inside an artist folder, F or U returns to the artist list.
From the root folder list F shows the root tracks. Playback, shuffle and
loop use the current folder. Stop before changing folders or devices.

~~~text
Up / -      Previous item (Ctrl-minus or plain minus)
Down / =    Next item (Ctrl-equals or plain equals)
P / Return  Open folder or play selected song
Space       Stop
R / L       Shuffle remaining order / repeat playlist
S           Toggle five-second skip for file, size or format errors
D           Toggle channel 10 drums (mute does not route to another port)
1-5         GAIA, SC-55, FB-01, EMT-10, General MIDI
Esc         Stop and restore the DOS screen

~~~

Meters read 1-9, 0 (channel 10), then A-F (channels 11-16).
The outlined level area shows 16 MIDI note velocities. The progress bar
uses the Pico's 20-step timing value, giving 5% increments.
The list shows six rows per page, with up to 32 display characters on
the selected line. Long labels preserve the beginning and ending. The
player uses the actual path. Up to 64 tracks and 64 root folders, FAT
directory order, first 1024 entries scanned per directory. A plus sign
indicates a limit. Long names without FAT short aliases share a 4096-byte
pool per directory. Use ASCII names for predictable Atari display.

