# PICO UI • Atari XL/XE/XEGS

Build from the repository root with Python 3.12 and py65. Set up the test dependency once with `python -m pip install py65==1.2.0`. Then run the following Windows command.

    powershell -File .\PICO\tools\build_gaia.ps1 -Suite

The cross-platform equivalent is `python PICO/tools/build_pico_suite.py`. Output goes to `build-gaia-xex/suite`. The existing PowerShell switches for firmware and Git sync remain optional. The Windows workflow tests the suite and publishes the XEX files. No extra runtime files or resident driver are required by the UI.

## Screen conventions

- Use a blue playfield and border ($94), bright lettering ($9E) and the Atari ROM character set. Preserve specialist glyphs and GTIA colour meters. The header is a 40-cell inverse strip with PICO, the application name, and a right-aligned normal-video version.
- Put current values and the working surface above the action strip. Use inverse legends for available keys. Preserve application-specific shortcuts, confirmation prompts and ESC behaviour. In mixed screens six rows precede and six follow the 320×96 bitmap. The two text blocks can point to separate offsets.
- For determinate work, use a bracketed bar with 16 cells by default and 20 for JUKEBOX. In ANTIC 2, use inverse space (screen byte $80, ATASCII $A0) for a continuous solid fill and dots for the unplayed portion. The last cell lights only on completion. The GAIA restore bar counts processed controls, including unchanged controls. DOS file tools keep their byte counter and use a moving marker for unknown sizes. Their title fits the E: editor margins.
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

## Initial coverage

The 13 full-screen applications are GAIADIAG, GAIADUMP, GAIAVIEW, GAIAEDIT, GAIALIB, GAIASTUD, MIDIMON, PIANO, AXIOM, JUKEBOX, PIANOTUT, SONGTUT and CHORDTUT. IMPORT2, EXPORT2 and XFERSYNC use the console variant. IMPNEW is an alias for IMPORT2. Other clients, including firmware maintenance, serial terminal and the Windows file manager, retain their own interfaces.

Compared with branch revision 3d34880 the 16 distinct XEX files total 138,134 bytes versus 169,342 previously. This comparison excludes IMPNEW. The figures describe file sizes. Fixed buffers and load addresses still reserve memory at runtime.

References include Mapping the Atari (SDMCTL, COLOR2 and CHACT) and the [WUDSN XL/XE tutorials](https://www.wudsn.com/index.php/productions-atari800/tutorials).
