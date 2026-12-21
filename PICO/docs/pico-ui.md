# PICO UI • Atari XL/XE/XEGS

Build from the repository root with Python 3.12 and py65. Set up the test dependency once with `python -m pip install py65==1.2.0`. Then run the following Windows command.

    powershell -File .\PICO\tools\build_gaia.ps1 -Suite

The cross-platform equivalent is `python PICO/tools/build_pico_suite.py`. Output goes to `build-gaia-xex/suite`. The existing PowerShell switches for firmware and Git sync remain optional. The Windows workflow tests the suite and publishes the complete native XEX build, manifest and tutor MIDI files in one artifact. No extra runtime files or resident driver are required by the UI.

## Screen conventions

- Use JUKEBOX as the design reference: blue playfield and border ($82), bright lettering ($9E), the shared custom font, inverse titles/key legends, edge rails and raster section rules. Preserve specialist glyphs, full text width where needed, and GTIA colour meters. The header is a 40-cell inverse strip with PICO, the application name and right-aligned version.
- Put current values and the working surface above the action strip. Use inverse legends for available keys. Preserve application-specific shortcuts, confirmation prompts and ESC behaviour. In mixed screens six rows precede and six follow the 320×96 bitmap. The two text blocks can point to separate offsets.
- For determinate work, use a bracketed bar with 16 cells by default and 20 for JUKEBOX. For full-screen panels use the continuous outlined progress glyphs; DOS uses inverse space for a continuous solid fill and dots for the unplayed portion. The last cell lights only on completion. The GAIA restore bar counts processed controls, including unchanged controls. DOS file tools keep their byte counter and use a moving marker for unknown sizes. Their title fits the E: editor margins.
- Maintain live displays incrementally. The GAIA panels compare ADSR values, the tutors update key masks and the monitor family avoids rewriting its idle text. The UI does not install DLIs or replace OS vertical blank routines. Leave MIDI and disk servicing to the application.

## Adding a tool

Import `pico_ui` from PICO/tools. Pass the existing ASM instance and a 40-column screen base to UI. Emit the application entry point first. Place any required routines after the application returns. Call finish once, after all code and data. Use the returned bytes as the code segment.

    import pico_ui as ui
    from asm6502 import ASM
    a = ASM(0x4000)
    panel = ui.UI(a, 0x8000)
    panel.text(0, 0, ui.title('PATCH BANK', '0.1'))
    panel.text(23, 1, ui.options('RETURN OPEN   ESC EXIT'))
    a.e(0x60)
    code = panel.finish()
    display_list = ui.display(0x8000, 0x8400)

This fragment assumes the caller provides display setup and restoration. Apply ui.PALETTE through OS shadow registers. Use ui.display(screen, dl, bitmap, bottom, height) for mixed layouts. The builder rejects display list and screen fetches crossing ANTIC boundaries. Set bottom to the row index of the second text block in RAM. Keep BASIC ROM and DOS MEMLO in mind when placing XEX segments.

Text accepts uppercase ASCII or pre-encoded screen bytes. Short writes use immediate stores. Longer strings are pooled by value and copied with an indexed loop. X and Y survive text writes. A and flags are scratch. The compact loop trades more cycles per character for space. Use direct stores for hot counters. UI.frame emits the frame routine once per application. UI.hexbyte returns high and low screen digits in X and A. UI.progress emits a bounded bar using an absolute byte counter and clobbers A, X and flags. No UI primitive reserves zero page. Keep labels prefixed ui_ free.

Register new builders and regression scripts in build_pico_suite.py. Check screen RAM, register restoration, transfer failures and exit paths. The timing of real ANTIC DMA, colour on CRTs and physical MIDI response require hardware checks.

## Application coverage

| Application family | Shared style / compatibility |
| --- | --- |
| JUKEBOX and MULTI | `Panel` and one shared player display renderer; RT1 with legacy fallback |
| MIDIMON, PIANO, AXIOM, AXREC, AXSTUDIO, MIDIDEV, PICOBUS, GAIADIAG, GAIADUMP | `Panel` for native status, meter and control views |
| GAIAVIEW, GAIAEDIT, GAIALIB, GAIASTUD | `GraphicPanel` with standard font and heading band, original dual envelope/keyboard rasters |
| PIANOTUT, SONGTUT, CHORDTUT | `GraphicPanel`, common font and rules, specialist keyboard/staff glyphs preserved |
| PCSYNC, WIFISYNC, PICOUPD, WIFI/IPCONFIG/PING/FTP/NETTIME | Shared full-screen panels and common SIO service calls |
| MIDISYN, MIDIDRUM, MIDISONG, MIDISFX | Shared native screens, GFX1 text and tile rows, MUS1 Pico-timed clips |
| NETTERM | Shared dashboard and VGA ANSI local shell |
| TELNET/TELNET80, TERM80/30, ANSI80, VGA diagnostics | Common title/control styling, preserve terminal screen codes and ROM font for text interoperability |
| IMPORT2, IMPNEW, EXPORT2, XFERSYNC, TIMESYNC | BW-DOS console variant, retains E: editor and existing prompts |
| RMTMIDI | Independent offline tracker with the shared font, inverse title/table header; does not yet send MIDI |
| DARK, REBOOT, KALEIDO | Purpose-built palette toggle, reboot and graphics demo; no unnecessary panel |

The complete native build is `python PICO/tools/build_atari_suite.py <new-output-directory> --complete`.
It validates every XEX structure and writes a SHA-256 manifest. In BW-DOS,
these executables can use the .COM extension without changing binary contents.
The VGA build separately produces the preserved VGAMULTI and terminal clients.

References include Mapping the Atari (SDMCTL, COLOR2 and CHACT) and the [WUDSN XL/XE tutorials](https://www.wudsn.com/index.php/productions-atari800/tutorials).

## Standard navigation for new and updated applications

Use pico_ui.navigation_keys in navigation mode. Up and minus move up, Down and equals move down, Left and plus move left, Right and asterisk move right. Accept the four Ctrl-arrow combinations as well. For CIO K: use atascii=True. For raw CH use the default. Preserve literal input in editors, terminal sessions and confirmation prompts.

Move any former minus action to < and plus action to >. Use Shift+= and Shift+* for separate equals and asterisk actions, when present. Check SHIFT_EQUALS and SHIFT_STAR in CH before CIO translates the key. Keep navigation independent of value changes. Update key legends and test cursor movement and value changes separately.
