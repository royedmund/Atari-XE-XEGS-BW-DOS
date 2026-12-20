# VGA MIDI player 0.7.32 · Pico 2 W trial

![VGAMULTI instrument display](preview.png)

Use the [VGA SC-55 build](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/vga-sc55.yml) and download VGAMULTI-0732. Back up the SD card, copy ATARISIO.UPD into UPDATE and install via PICOUPD. Keep the 0.7.30 VGAMULTI.COM and VGAMUSIC.COM clients used with 0.7.31. The [automatic SC-55 setup](../VGASC55/README.md) is unchanged.

In either player, press **R** then **P** or Return. Every eligible MIDI file under /MIDI has the same chance on each draw, including files in the root and nested folders. The previous song is excluded unless it is the only one. Earlier songs can recur. Space stops playback or cancels a search. Press R again for sequential playback.

The Pico uses its SDK random generator and one running selection across the [existing incremental scan](../VGARANDOM/README.md). This replaces folder weighting. The same limits apply, including 11 levels below /MIDI and 511-byte directory paths. Hidden, system and inaccessible folders are skipped.

VGAMULTI displays 24 characters per filename with the middle shortened when needed. The selection line retains the browser's 32-character title. INSTRUMENT follows MODULE and shows the destination voice for each allocated channel. SC-55 names use the 128 General MIDI base programs, without GS bank variations. Yamaha names use the 12 translated EMT-10 voices. RD-6 shows Drums when enabled. PATCH remains zero-based.

For source builds apply player.patch from the repository root after the VGASC55 overlay, as in the workflow. The patch also updates the renderer and scan tests for this build only.
