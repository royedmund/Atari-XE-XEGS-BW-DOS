# Pico 2 W VGA music, terminal and graphics · 0.7.43

[VGASAA](../../docs/vgasaa.md) uses a dedicated Midi2SAA output and requires 0.7.43.

[VGAGAIA setup, MIDI filtering and SC-55 recovery](../../docs/vgagaia.md). Read before connecting the GAIA.

[Download the current combined kit](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/vga-sc55.yml).

This is the maintained VGA trial for the Atari XEGS / XL / XE and Pico 2 W. Use the [wiring guide](wiring.md) and [terminal reference](terminal.md). The Atari keyboard and composite output remain independent from the Pico's 640 × 480 VGA monitor. The original single-display JUKEBOX and standard firmware remain available.

## Install

**Use the [original eight-colour wiring](wiring.md).** Back up the card. Install the 0.7.42 VGA update only on a compatible Pico 2 W A/B installation using /UPDATE/ATARISIO.UPD and PICOUPD on composite. Verify the new version before launching VGA8. Preserve your working PICOHD.IMG. Copy individual applications or test the clean image on a spare card. The XEGS and Pico 2 W passed the 0.7.41 hardware colour-bar test at 640 × 480. Individual application tests on real hardware are still pending. VGAGAIA needs the matching VGA8 firmware, even on a working 0.7.41 board. Exit WIFISYNC before launching a VGA application.

| Location | Clients / files |
|---|---|
| D2:>TOOLS | MANDEL.COM, MANDEL.LST (with BASIC bridge), PICOBUS.LST |
| D2:>MUSIC | VGAGAIA.COM, VGAMULTI.COM, VGAMUSIC.COM, compatible VGAPLAY.COM, MIDISYN.COM, MIDIDRUM.COM, MIDISONG.COM, MIDISFX.COM |
| D2:>COMMS | ANSI80.COM, TERM80.COM, TERM30.COM, VGA8.COM, VGA8DIAG.COM, VGATEST.COM, VGAALT.COM, NETTERM.COM |
| SD /MIDI | Your MIDI folders, GAIARIG.MID, FIRST.MID and DRUMS.MID |

## VGAGAIA with GAIA SH-01

Use [GAIARIG.MID](GAIARIG.MID) to check piano priority and the percussion split. RD-6 receives channel 16. Block channels 1 and 16 only on the GAIA feed. Follow the [setup guide](../../docs/vgagaia.md) before sending SysEx. After exit, [SC55ON.SYX](SC55ON.SYX) can restore standard SC-55 receive channels. It cannot recover custom assignments.

## VGAMULTI with SC-55

VGAMULTI shows the 14-row track list and live route table on VGA, with source, policy, module, instrument, destination channel and zero-based patch. The Atari composite screen displays 16 source-channel activity meters. VGAMUSIC uses the same meters with a single-device browser and uniform random song selection. VGAPLAY is retained for existing installations.

Use the shared DIN chain from the Pico USB-MIDI OUT to RD-6 IN, RD-6 THRU to EMT-10 IN and EMT-10 THRU to SC-55 IN. Configure the RD-6 OUT as THRU, Yamaha to channel 1 with Omni off and program changes enabled, RD-6 to channel 10, and SC-55 Device ID 17 with Rx SysEx on and standard part/channel mapping. The Pico automatically disables SC-55 parts 1 and 10 on VGAMULTI launch. The VGA status reports message transmission. Mix the three audio outputs independently.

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

Other melodic parts go to the SC-55 on channels 2–9 and 11–16, with channel 16 temporarily reserved when split percussion requires it. The automatic Roland setup and existing cabling still apply. While stopped, use C/B to select a row, E to cycle policy, T to restore Auto. EMT* pins a source. Key 1 limits Yamaha to direct piano matches. Key 2 restores All 12.

Play FIRST.MID. SRC 05 piano enters first on the Roland. SRC 01 flute joins on the Roland. SRC 03 strings enters third on Yamaha channel 1, patch 006. The RD-6 plays the selected kick, while the snare goes to the SC-55.

## Split percussion

During validation the Pico selects one sounding GM drum key for the whole song. The first exact RD-6 note wins. If none occurs, the first related note wins. Repeated hits and note-offs follow the same route. Silence and velocity-zero releases do not claim a voice. Other percussion, including related keys, retains its original note number on the Roland. With no match the entire drum part goes to the Roland. D mutes both drum outputs.

| RD-6 voice | Direct key | Related GM keys |
|---|---|---|
| Kick | 36 | 35 |
| Snare | 40 | 37, 38 |
| Low tom | 45 | 41, 43 |
| High tom | 50 | 47, 48 |
| Clap | 39 | |
| Cymbal | 51 | 49, 52, 53, 55, 57, 59 |
| Open hat | 46 | |
| Closed hat | 42 | 44 |

For songs needing Roland percussion, VGAMULTI temporarily turns off Roland melodic part 16 and moves rhythm part 10 to receive channel 16. Channels 2–9 and 11–15 remain available for 13 Roland melodic parts. Exhausting these channels stops playback. After Stop or completion the player sends the standard VGAMULTI settings again, rhythm part off and part 16 back on 16. These are one-way GS messages. After a cable or power interruption verify those settings before continuing. To return to normal GM use, restore parts 1, 10 and 16 to their own channels. Source drum kit changes are not forwarded.

Copy DRUMS.MID to /MIDI and play with Random off. The first four beats should come only from the RD-6. The next twelve should come only from the SC-55. The VGA row for SRC 10 should show Kick. Check the outputs separately. The December 20 photo confirms live playback and the selected RD-6 voice on the VGA display. Isolated audio-output verification is still pending.


## Random playlist

Press R then P or Return. The Pico draws up to 14 distinct tracks from the whole supported /MIDI tree, shuffles them and shows the playback order under MIDI TRACKS. Each file has equal odds of inclusion. The scanner supports 11 nested levels and directory paths up to 511 bytes. Identical filenames in different folders are separate songs.

- Minus and equals or Up and Down move to the previous or next visible row and wrap at either end. During playback they start that song.
- Space stops. Choose a row and press P to play it. Space also cancels a pending search.
- Automatic advance builds another batch after the last row. Songs may recur between batches. The first track avoids the previous one when possible. L repeats the displayed order instead.
- Press R again to stop and return to the root browser. F or U also leaves a stopped playlist. Lists reside in memory only.

## Build and validation

Use a clean checkout of main and the combined workflow for the pinned SDK, FatFs, compiler flags and host tests. The current firmware patch replaces the successive VGA overlays without changing the standard non-VGA firmware. Apply it once from the repository root in a disposable checkout.

```sh
git apply --check PICO/experimental/VGA/firmware.patch
git apply PICO/experimental/VGA/firmware.patch
mkdir -p release
python PICO/experimental/VGA/build.py release/VGAGAIA.COM --gaia
python PICO/experimental/VGA/build.py release/VGAMULTI.COM --multi --tree-random
python PICO/experimental/VGA/build.py release/VGAMUSIC.COM --tree-random
python PICO/tools/build_term80.py release
python PICO/tools/build_media.py --check
```

The workflow rebuilds and compares the Atari clients byte for byte, exercises the native PAL/NTSC programs, terminal parser, display, playlist, routing, USB messages, streamed MIDI and folder scans, and packages the actual Pico 2 W firmware with SHA-256 checksums.

References
- [RD-6 Quick Start Guide, MIDI note table](https://mediadl.musictribe.com/media/PLM/data/docs/RD-6/RD-6_QSG_WW.pdf)
- [Roland SC-55 Owner's Manual, MIDI implementation](https://cdn.roland.com/assets/media/pdf/SC-55_OM.pdf)

For startup failures use [VGA8DIAG 1.2](../../docs/vga8diag.md). The 0.7.41 firmware uses two cycles per pixel, relocatable PIO programs and independent RGB111 pixels. Existing 0.7.40 applications remain compatible.
