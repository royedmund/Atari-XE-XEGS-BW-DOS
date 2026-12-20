# VGAMULTI 0.7.33 · Pico 2 W trial

![VGAMULTI playlist](preview.png)

Back up the card. Install ATARISIO.UPD from UPDATE via PICOUPD and replace D2:>MUSIC>VGAMULTI.COM with the matching client. Keep VGAMUSIC.COM. The new VGAMULTI checks for the new firmware on launch. Copy FIRST.MID into the physical SD card's MIDI folder for a listening test.

## Automatic routing

All 12 is now the default. The Pico reads the program at each source's first audible Note On during normal song validation. A sounding part without a program uses GM 0. Silent sources, muted parts, SC55-only parts and drums cannot claim the Yamaha.

The first direct match from SRC 01 to 16 wins, regardless of note arrival order. The following numbers are zero-based.

| GM program | Yamaha voice | Patch |
|---|---|---|
| 0, 1 | Piano 1, 2 | 0, 1 |
| 4, 5 | Electric Piano 1, 2 | 2, 3 |
| 6 | Harpsichord | 4 |
| 24, 25 | Guitar | 5 |
| 48, 49 | Strings | 6 |
| 61 | Brass | 7 |
| 52, 53 | Choir | 8 |
| 32 | Upright Bass | 9 |
| 33, 34 | Electric Bass | 10 |
| 36, 37 | Slap Bass | 11 |

If no direct match exists, the Pico favours related families such as violin to Strings or trumpet to Brass, then more distant substitutes such as flute to Choir. Ties favour the lowest SRC. These approximations are subjective. The chosen source retains physical channel 1 throughout the song. Later program changes use the closest available Yamaha voice. INSTRUMENT and PATCH show the output voice.

Other melodic parts go to the SC-55 on channels 2–9 and 11–16. Drums stay on RD-6 channel 10. The automatic Roland setup and existing cabling still apply. While stopped, use C/B to select a row, E to cycle policy, T to restore Auto. EMT* pins a source. Key 1 limits Yamaha to direct piano matches. Key 2 restores All 12.

Play FIRST.MID. SRC 05 piano enters first on the Roland. SRC 01 flute joins on the Roland. SRC 03 strings enters third on Yamaha channel 1, patch 006. The RD-6 plays kick and snare.

## Random playlist

Press R then P or Return. The Pico draws up to 14 distinct tracks from the whole supported /MIDI tree, shuffles them and shows the playback order under MIDI TRACKS. Each file has equal odds of inclusion. The scanner supports 11 nested levels and directory paths up to 511 bytes. Identical filenames in different folders are separate songs.

- Minus and equals or Up and Down move to the previous or next visible row and wrap at either end. During playback they start that song.
- Space stops. Choose a row and press P to play it. Space also cancels a pending search.
- Automatic advance builds another batch after the last row. Songs may recur between batches. The first track avoids the previous one when possible. L repeats the displayed order instead.
- Press R again to stop and return to the root browser. F or U also leaves a stopped playlist. Lists reside in memory only.

The earlier player manuals describe older behaviour. For this version apply player.patch after the 0.7.32 patch as shown in the VGA SC-55 workflow.
