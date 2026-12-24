# BW-DOS 1.5 — PICO MIDI Edition

**Atari XL/XE/XEGS + Raspberry Pi Pico 2 W**

An Atari SIO coprocessor for BW-DOS storage, USB-MIDI, Wi-Fi file transfer and dual-screen VGA applications. The Atari handles its native keyboard, DOS and graphics while the Pico handles MIDI playback, storage and networking.

## VGASAA · Midi2SAA on VGA8 0.7.43

[Setup and controls](PICO/docs/vgasaa.md) for the DOS dual SAA1099 synthesizer. Use **VGASAA-Firmware-0743** with the supplied M2SPRE.CFG. Press + and * while stopped to select a preset. B and C isolate individual melodic channels. The other jukeboxes retain their own routing.

## Pico 2 W VGA8 0.7.42

[Download a successful VGA8 build](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/vga-sc55.yml?query=branch%3Amain+is%3Asuccess) and open **Artifacts**.
Choose **VGAGAIA-Firmware-0742** for an existing installation or **PICO-VGA8-0742** for the complete application suite, SDK and clean four-volume image.
The [0.7.42 test build](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/runs/50946699225) passed compilation and automated tests. The new MIDI setup still needs a physical bench test.

1. Back up your card and keep your populated `PICOHD.IMG`. The supplied image starts with empty user volumes.
2. On an existing Pico 2 W A/B installation, put `ATARISIO.UPD` in `/UPDATE` on the physical SD card. Run `D2:>TOOLS>PICOUPD` on the Atari and confirm 0.7.42. See [update and recovery](PICO/docs/pcsync-update.md).
3. Copy `VGA8DIAG.COM` to `D2:>COMMS` and `VGAGAIA.COM` to `D2:>MUSIC` if keeping your image. Run [VGA8DIAG](PICO/docs/vga8diag.md) before connecting the MIDI rig. The [eight-colour wiring](PICO/experimental/VGA/wiring.md) is unchanged.

### Choose the MIDI player

Both players use VGA for the browser and the Atari monitor for 16 source meters. Their MIDI wiring differs.

| Player | EMT-10 on channel 1 | RD-6 | Remaining instruments |
| --- | --- | --- | --- |
| [VGAGAIA.COM](PICO/docs/vgagaia.md) | Piano first, then other supported voices | Channel 16, all mapped drum hits | GAIA PCM, with other percussion on 10. All SC-55 parts disabled. |
| [VGAMULTI.COM](PICO/experimental/VGA/README.md#vgamulti-with-sc-55) | First matching source | Channel 10, one selected drum voice | SC-55 melody and remaining percussion |

**Before pressing Return in VGAGAIA**, filter channels 1 and 16 on the GAIA input only. Pass SysEx. Set the RD-6 to 16, EMT-10 to 1 with Omni off, and SC-55 to device ID 17 with Rx SysEx enabled. Without filtering, GAIA can double the other instruments.

Copy [GAIARIG.MID](PICO/experimental/VGA/GAIARIG.MID) to `/MIDI` for a short listening test. The SC-55 can stay silent after exit. Read the [restore instructions](PICO/docs/vgagaia.md#startup-messages-and-recovery) before switching back to VGAMULTI.

## Build the current source on Windows

With Ubuntu in WSL configured, run this from the repository root in PowerShell.

```powershell
.\Build-WSL.ps1 -Full
```

The [WSL build guide](PICO/docs/build-wsl.md) covers setup, individual
build modes, output paths and troubleshooting. The full build produces
Standard and eight-colour VGA8 firmware **0.7.42**, applications, SDK
and a fresh BW-DOS image. It verifies the release without flashing hardware.

To learn how the Atari talks to the Pico, start with the
[annotated BASIC and 6502 Mandelbrot tutorial](PICO/atari/demos/mandelbrot/README.md)
or [follow a single BASIC call](PICO/docs/protocol.md#follow-a-single-call-through-the-code).

## VGAMULTI · real hardware

![VGAMULTI running firmware 0.7.34 on the real XEGS setup](PICO/docs/images/vgamulti/vga.webp)

*20 December 2026 — VGAMULTI running on real hardware. The 14-track random playlist, Yamaha EMT-10 Piano 1, SC-55 instruments, RD-6 Cymbal and playback progress are visible on firmware 0.7.34.*

| Atari composite output | Dual-screen development bench |
| --- | --- |
| ![Sony CRT showing the 16-channel MIDI activity display](PICO/docs/images/vgamulti/composite.webp) | ![Atari XEGS, Sony CRT, VGA monitor, Yamaha EMT-10 and Roland SC-55 on the development bench](PICO/docs/images/vgamulti/bench.webp) |
| Native Atari 16-channel colour meters | Independent displays, photographed with firmware 0.7.33 |

[Watch the bench demonstration](PICO/docs/images/vgamulti/demo.mp4) — full 99-second hardware recording with audio, compressed for the repository.

### Earlier packaged release and current build workflows

[**XEGS VGA 0.7.35 · Revision 2**](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/releases/tag/xegs-vga-0.7.35-r2) includes a fresh PICOHD.IMG, the VGA update, Wi-Fi File Manager 1.7 and optional SD extras.
Back up your current image before replacing it. D3 and D4 start empty.
Keep WIFI.CFG on the physical SD card for network time.
D1 loads DOS/PATH.SYS and runs the following STARTUP.BAT without the help screen.

```text
PATH.SYS D1:>DOS;D2:>TOOLS;D2:>MUSIC;D2:>COMMS
CLOCK.SYS ON
TIMESYNC
DARK
```

| Build | Includes |
| --- | --- |
| **[Pico 2 W VGA trial 0.7.42](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/vga-sc55.yml)** | VGAGAIA, VGAMULTI, VGAMUSIC, compatible VGAPLAY, ANSI80, NETTERM, TERM80/30, VGA8, GFX1 graphics, MIDISYN/MIDIDRUM/MIDISONG/MIDISFX, MANDEL.COM and MANDEL.LST, diagnostics, FIRST.MID, DRUMS.MID and ATARISIO.UPD |
| [Standard Pico 2 W firmware 0.7.20](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/wifi.yml) | BW-DOS storage, original MIDI player, USB-MIDI and Wi-Fi |
| [Wi-Fi clients](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/wifi-client.yml) | Windows File Manager 1.7, PCSYNC 1.3, Atari network commands |
| [Native Atari UI suite](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/pico-ui.yml) | MIDI tools, tutors, GAIA workstation and PICO utilities |

Back up your SD card and PICOHD.IMG. Choose the build matching your hardware and applications. Install a newer ATARISIO.UPD from the physical SD card's /UPDATE directory using D2:>TOOLS>PICOUPD. Keep your existing image and settings. [Update and recovery procedure](PICO/docs/pcsync-update.md).

## Atari ↔ Pico development interface

[Programming guide and protocol diagram](PICO/docs/protocol.md) · [63 operation IDs](PICO/docs/protocol-calls.md) · [Atari BASIC demo](PICO/sdk/PICOBUS.LST) · [JSON registry](PICO/sdk/bus-v1.json)

Native 6502 and Atari BASIC clients share the PICO Bus v1 application interface.
The Atari initiates SIO calls and the Pico performs the requested work. The
SDK covers native SD transfers, network services, VGA terminals,
MIDI input and playback, sequence control and GAIA jobs. The native UI
workflow packages the BASIC listing, catalogue and both commands in the SDK directory.
[TIMESYNC.COM](PICO/docs/protocol.md#timesynccom) sets and verifies the BW-DOS clock
with ID 78. [PICOUPD.COM](PICO/docs/protocol.md#picoupdcom) uses IDs 90 and 91
for firmware preflight and status. Installation requires local confirmation.

## Common Atari application design and Pico real-time bus

The JUKEBOX interface is the reference for the native Atari applications:
shared legible typeface, blue/black palette, inverse title and key bands,
section rules, bounded status panels and progress indicators. GAIA's
envelope/keyboard views, PIANOTUT, SONGTUT and CHORDTUT use the same font
and section styling without reducing their graphics resolution. The
independent offline RMT MIDI editor uses the same font and table heading.
Terminal text and DOS commands retain their native character set and
purpose-built layouts.

Pico firmware 0.7.20 (standard) and 0.7.35 (VGA trial) add **RT1**,
a versioned real-time SIO discovery and telemetry service. JUKEBOX and
MULTI automatically combine timing and 16-channel meter updates when
RT1 is available and fall back to the established firmware commands on
earlier versions. PICOBUS reports capabilities and active service
ownership. The Pico remains responsible for MIDI timing, parsing, routing,
USB, buffering, sequencing and network operations. The Atari owns graphics,
keyboard controls and local lesson scoring.

See [PICO UI](PICO/docs/pico-ui.md) and the [RT1 protocol](PICO/docs/realtime-bus.md).
The two new firmware numbers are development builds pending physical
commissioning. Existing firmware 0.7.34 users should stay on the VGA
branch when upgrading; do not install the lower-numbered standard build.

## Dual-screen MIDI workstation

The routing below applies to VGAMULTI. For GAIA PCM playback use the [VGAGAIA guide](PICO/docs/vgagaia.md).

VGAMULTI uses the Pico VGA output for track browsing, routing, instrument names, channel/patch information and the playback clock. The Atari composite output displays 16 MIDI source-channel meters.

- **Random playlist** — press R then P to shuffle up to 14 distinct files from the entire supported /MIDI tree, including nested folders. Next and Previous follow the displayed order. At the end, a fresh list is generated unless Loop is enabled.
- **Automatic Yamaha routing** — the first matching sounding source from SRC 01–16 is assigned to EMT-10 channel 1. All 12 native voices are available, with approximate substitutes if no direct match exists.
- **Split percussion** — one best-matching drum voice goes to RD-6 channel 10. Remaining GM drum notes go to the SC-55 rhythm part on channel 16. Other instruments go to SC-55 melodic channels.
- **Playback** — tempo-aware SMF merging, support for larger streamed MIDI files, live elapsed and total time, profile selection and error skipping.

| Key | Action |
| --- | --- |
| P / Return | Play or open |
| Space | Stop |
| Minus / Equals or Up / Down | Previous / Next |
| R / L | Random / Loop |
| F / U | Browse / Parent |
| S / D | Skip errors / Mute drums |
| 1 / 2 | Piano / All 12 mode |
| C / B / E / T | Routing row navigation, policy cycle and reset (while stopped) |
| ESC | Exit |

[Installation, routing tables, test MIDI files and developer guide](PICO/experimental/VGA/README.md). The real-hardware photo confirms the active routing display and playback. Separate audio-output verification of the split percussion remains to be completed.

For the normal Atari display, retain [JUKEBOX.COM](PICO/docs/midi-jukebox.md) or [MULTI.COM](PICO/docs/multi-jukebox.md). These are the original single-screen clients.

## VGA graphics and BASIC

GFX1 in VGA8 firmware 0.7.42 exposes 640 × 480 plotting
through the shared Pico Bus SDK. Draw points, lines, rectangles and
circles, fill rectangles and circles, or send colour tile rows. The
original RGB111 wiring and two-colour-per-eight-pixel-group scanout are
retained. The Pico renders while Atari BASIC or 6502 code calculates.

![Expected 6502 Mandelbrot image at 640 × 480](PICO/atari/demos/mandelbrot/mandel.png)

See [GFX1 graphics protocol](PICO/docs/vga-gfx.md) and
[the Mandelbrot examples](PICO/atari/demos/mandelbrot/README.md).
The current VGA kit installs both MANDEL.LST and MANDEL.COM under
D2:>TOOLS. Host tests pass; hardware commissioning remains pending.

## Native Media SDK

VGA 0.7.39 introduces an original FabGL-inspired media architecture,
using the established PICO Bus, not the ESP32 drivers. GFX1 adds text
drawing; MUS1 schedules timestamped MIDI clips on Pico core 1; WF1
gains a local network shell (NETTERM). The Atari remains the
application and user-interface host.

[Media SDK and wire protocol](PICO/docs/media-sdk.md) ·
[Native music and network applications](PICO/atari/media/README.md).
The kit includes [MIDISYN (GAIA SH-01 editor) and MIDIDRUM 2.0](PICO/docs/dual-midi.md) (eight-voice RD-6 step
sequencer), MIDISONG (text-score songs), MIDISFX (MIDI effects) and
NETTERM (local commands and ANSI Telnet). Uses existing VGA wiring
and external MIDI instruments. The development kit requires hardware
commissioning.

## VGA terminal and Wi-Fi

[VGA 0.7.42](PICO/experimental/VGA/wiring.md) uses the original three colour GPIOs, GP10–12. Keep sync on GP14–15. Run VGA8.COM, then ANSI80.COM. RGB332 board support is deferred.

![ANSI80 colour palette, text styles and PC line drawing rendered by the VGA firmware](PICO/docs/images/ansi80.png)

*Framebuffer preview from the host test build.* To compare with hardware, send [ANSI80.ANS](PICO/docs/ANSI80.ANS) as raw bytes from the connected host. On Unix, run `cat ANSI80.ANS` from its directory. Keep the file in its original byte encoding.

TERM80.COM offers 80 × 25 text and an expanded VT102-compatible subset on VGA, with Atari keyboard and session controls on composite. TERM30 uses the full 80 × 30 screen. The shared [VT100-style bitmap font](PICO/fonts/README.md) is used by music and terminal displays.

| VGA terminal | Atari composite controls |
| --- | --- |
| ![TERM80 terminal connected to a Raspberry Pi running Debian](PICO/docs/images/term80-vga.webp) | ![Atari terminal connection controls](PICO/docs/images/term80-crt.webp) |

[Terminal reference](PICO/experimental/VGA/terminal.md) · [VGA wiring](PICO/experimental/VGA/wiring.md) · [Wi-Fi setup and commands](PICO/docs/wifi.md)

Use the SD root WIFI.CFG with your SSID and password. Wi-Fi starts when needed and releases the hardware when the session ends. USB MIDI and Wi-Fi sessions share resources, so exit one before starting the other. Telnet and FTP are plaintext and the file-sharing protocol is unauthenticated. Use a trusted private LAN only.

| Command | Function |
| --- | --- |
| WIFISYNC / PCSYNC | Authorise file sharing and display local IP |
| IPCONFIG / PING | Network status and connectivity |
| TELNET / TELNET80 | Single-screen text terminal |
| ANSI80 / VGA8 | Colour Telnet and eight-colour test chart |
| TERM80 / TERM30 | Pico VGA Telnet terminal |
| FTP | Download to SD TRANSFER |
| NETTIME / TIMESYNC | Network time and BW-DOS clock |

## Storage and Windows file management

The SD card hosts PICOHD.IMG, a 67,107,216-byte virtual hard disk with four BW-DOS partitions. FAT32 folders /MIDI, /TRANSFER, /TUTOR and /UPDATE are separate from the disk image.

| Drive | Purpose | Windows access |
| --- | --- | --- |
| D1 | SYSTEM | Read-only |
| D2 | DEV (TOOLS, MUSIC, COMMS) | Create and overwrite |
| D3 | MUSIC | Create and overwrite |
| D4 | WORK | Create and overwrite |
| D8 | Optional removable ATR | Read-only |

- [Disk layout and migration](DISKS/README.md) — v003 organised commands, optional v004 startup and archived/recovery images.
- [Offline Windows PICOHD File Manager](PICO/docs/picohd-manager.md) · [Download portable Windows x64 app](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/releases/download/picohd-manager-v1.0/PICOHD-File-Manager-v1.0.zip). Open a local PICOHD.IMG to browse, copy, rename, create folders and delete within writable volumes. Save creates a verified backup.

### Wi-Fi File Manager and WIFISYNC

- [Online Windows File Manager](PICO/docs/windows-transfer.md). Start WIFISYNC or press W in PCSYNC to authorise sharing, enter the displayed IP and wait for SYNC READY. Changed D2–D4 uploads use a journal and perform an Atari cold start. Reconnect and verify installed files. Native online mkdir, rename and delete are not implemented.
- [IMPORT2 and EXPORT2](PICO/atari/bwtools/transfer/README.md) exchange files with the FAT TRANSFER directory. D1 protection applies to PC writes.

Keep the Atari and Pico powered during an install. Do not reset or repeat a write if acknowledgement is lost. For remote firmware staging, explicitly enable WIRELESS_UPDATE, finish sharing and confirm the update locally with PICOUPD. [Recovery and update details](PICOUPD/README.md).

## MIDI tools and applications

| Application | Documentation |
| --- | --- |
| MIDI monitor and live keyboard | [MIDIMON](PICO/docs/midimon-bw.md) · [PIANO](PICO/docs/piano-bw.md) · [Device profiles](PICO/docs/midi-profiles.md) |
| Recording and playback | [AXIOM](PICO/docs/axiom-bw.md) · [AXREC](PICO/docs/axiom-record.md) · [AXSTUDIO](PICO/docs/axiom-studio.md) |
| GAIA SH-01 workstation | [GAIA development and commissioning](PICO/docs/gaia-studio.md) |
| Music tuition | [Song Tutor](PICO/docs/song-tutor.md) · [Chord Tutor](PICO/docs/chord-tutor.md) · [Piano Tutor](PICO/docs/piano-tutor.md) |
| Shared Atari UI and coprocessor calls | [PICO UI](PICO/docs/pico-ui.md) · [PICO Bus](PICO/docs/pico-bus.md) · [PICOBUS dashboards](PICO/docs/pico-panels.md) |
| Graphics demonstration | [KALEIDO](PICO/atari/demos/kaleido/README.md) |

The GAIA editor, patch librarian and tutor/recording tools remain experimental where hardware commissioning is incomplete.

## Hardware and circuit diagram

```mermaid
flowchart TD
  A["Atari XL / XE / XEGS"] <-->|SIO via level protection and buffer| P["Pico 2 W"]
  P <-->|SPI0| D[microSD]
  P <-->|Wi-Fi TCP 2350| W[Windows File Manager]
  P -->|VGA| V[VGA monitor]
  A -->|Composite| C[Sony CRT]
  P -->|USB host| M[USB-MIDI adapter]
  M --> R["RD-6"]
  R -->|THRU| Y["EMT-10"]
  Y -->|THRU| S["SC-55"]
```

[Full SIO wiring and electrical precautions](PICO/docs/hardware-wiring.md) · [VGA wiring](PICO/experimental/VGA/wiring.md) · [Multi-module MIDI connections](PICO/experimental/VGA/README.md)

## Build a clean Pico 2 W release

For both current firmware variants, follow the [WSL build guide](PICO/docs/build-wsl.md).

For the older Windows-only standard build and clean image, use PowerShell from D:\downloads\Atari-XE-XEGS-BW-DOS with the project toolchain installed.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Rebuild-2W.ps1 -FromScratch
```

This creates a separate clean image. Keep your populated card and backup. For offline migration use -BaseImage with your backed-up image instead. The [VGA build guide](PICO/experimental/VGA/README.md) documents the separate current VGA trial and matching client builds.

[PICO integration](PICO/README.md) · [Milestone gallery](PICO/docs/milestone-gallery.md) · [Pre-consolidation development history](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/tree/5a7b48b7ec291faa68ef799c292dce614123aa04)

The old numbered VGA trial folders and superseded workflows have been consolidated into PICO/experimental/VGA. Earlier builds, diagrams and release notes remain in Git history. The standard firmware, original BW-DOS sources and intentional disk/recovery archives remain in place.

## Credits and original BW-DOS

BW-DOS 1.5 is maintained by Holger Janz, building on the original BW-DOS by Jiří Bernášek (BEWESOFT). The software is SpartaDOS-compatible and designed for 8-bit Atari systems with at least 16 KB RAM. Original sources, manuals and master images are preserved in this repository. Use MAN COMMANDS, MAN DIR and MAN ERRORS for DOS help.

- [BW-DOS 1.5 manual](BW-DOS%201.5.pdf) · [BW-DOS 1.5 – Manual and History (Holger Janz & Jiří Bernášek)](https://www.epubli.com/shop/bw-dos-1-5-9783565419982) (ISBN 978-3565419982)
- [AtariTerm](https://github.com/ivop/atariterm), [MIDIMuse / MIDIMON](https://github.com/ivop/midimuse/tree/master/software/midimon) — Ivo van Poorten
- [Ice-T XE](https://github.com/itaych/Ice-T) — Itay Chamiel
- [FabGL2](https://github.com/fdivitto/FabGL2) and the [FabGL library examples](https://www.fabglib.org/) — special thanks to the developers and contributors for inspiring the graphics, MIDI music applications, sequencer and terminal components of our PICO Media SDK. Although the ESP32-based FabGL architecture differs considerably from our Atari and Raspberry Pi Pico 2 W architecture, its influence can be seen in our approach to coprocessor-assisted graphics, musical tools and terminal services. Our implementations are original adaptations of those concepts, using the existing PICO Bus, MIDI, VGA and networking modules.
- [pico_fatfs](https://github.com/elehobica/pico_fatfs) · [ATasm](https://github.com/CycoPH/atasm) · [RASTER Music Tracker](https://github.com/raster-atari-org/RASTER-Music-Tracker)
- [Atari-XE-Midi-Player](https://github.com/royedmund/Atari-XE-Midi-Player) — frozen original project, development continues here.
