# BW-DOS 1.5 — PICO MIDI Edition

**Atari XL/XE/XEGS with Raspberry Pi Pico 2 W** · BW-DOS 1.5, SIO storage, USB-MIDI and Wi-Fi networking.

**Pico 2 W release candidate 0.7.19** · Windows Wi-Fi File Manager 1.7 · PCSYNC 1.3 · PICOBUS 1.1. The previous 0.7.6 build demonstrated wireless D2 installation on hardware. Test this release on a backed-up system.

[Multi Jukebox 1.0 and firmware 0.7.19](PICO/docs/multi-jukebox.md) · [Previous release 0.7.18](PICO/docs/release-0718.md)

The default image starts with `MAN HELP` only. Existing installations can keep their image and Wi-Fi settings. Updating firmware leaves files on the card in place. See the [image migration guide](DISKS/README.md#v003--organised-bw-dos-commands) to clean up a backup.


## PICOHD v004 startup image

[Build and test the optional PATH.SYS image](PICO/docs/path-image.md) with automatic clock synchronisation, DARK and command lookup across DOS, TOOLS, MUSIC and COMMS. Hardware testing is pending.

## Remote firmware updates require PCSYNC

Use `D2:>COMMS>PCSYNC` and press **W**, or start `WIFISYNC`. Only enable `WIRELESS_UPDATE=YES` for staging on a trusted LAN. Exit sharing before confirming installation in PICOUPD. [Procedure and recovery](PICO/docs/pcsync-update.md).

## Pico 2 W Wi-Fi · 0.7.19

[Installation and commands](PICO/docs/wifi.md) · [SD configuration template](PICO/firmware/wifi/WIFI.CFG.example) · [Firmware builds](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/wifi.yml) · [Atari and Windows builds](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/wifi-client.yml)

**BW-DOS clock** · Run `D1:>DOS>CLOCK.SYS ON` once per boot if needed, then `D2:>TOOLS>TIMESYNC`. [Sydney daylight saving and fixed UTC offsets](PICO/docs/wifi.md#bw-dos-clock).

USB MIDI and Wi-Fi both start off. The first MIDI command starts USB discovery. Wi-Fi waits for the USB host to stop, and MIDI waits for radio shutdown. Stop playback and exit live sessions before switching. After 30 seconds without MIDI commands an idle host shuts down. Reselect the device after a disconnect. USB power stays on.

Wi-Fi starts when you launch a network app and shuts down on exit. Legacy `AUTOCONNECT` settings are ignored. JUKEBOX needs no configuration changes. Open file sharing with **WIFISYNC** or **PCSYNC** then **W**.

| Command in D2:>COMMS | Operation |
| --- | --- |
| WIFISYNC | Show the local IP, start LAN transfers and restart the Atari after a changed image is installed. |
| IPCONFIG | Show the assigned IPv4 address and gateway. |
| PING | Enter a host and press RETURN, or press RETURN alone to test the gateway. Requires 0.7.2. |
| TELNET | Enter a BBS host and optional port in the 40-column terminal. SELECT exits. |
| TELNET80 | Experimental 80 × 25 bitmap terminal. Use 0.7.11 for packed screen updates. |
| FTP | Press G to download the configured file to the SD TRANSFER folder. |
| NETTIME | Request network time. |

Use a spare Pico 2 W and a backed-up SD copy for commissioning. The Windows client can stage a newer W firmware package when explicitly enabled. Installation requires local confirmation on the Atari. Use a trusted LAN because file data, FTP and Telnet are unencrypted.

### Wi-Fi File Manager and WIFISYNC

Use the [Windows and Atari clients](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/wifi-client.yml)
with [Pico 2 W firmware 0.7.19](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/wifi.yml).
Windows versions 1.1 to 1.7 use the same WF2 protocol. Upgrading from 0.7.6 only requires the new firmware. Replace PICOBUS.COM in D2:>TOOLS for the updated dashboard.

1. Back up the card. For a first client installation, power off and copy the newer ATARISIO.UPD into the
   physical SD UPDATE folder. In the offline PICOHD File Manager, replace
   PCSYNC.COM, WIFISYNC.COM and WIFI.COM in `D2:>COMMS`. Save the image.
   Keep the existing Minimal startup and other files.
2. Keep SSID and PASSWORD in the SD root WIFI.CFG. Under [NETWORK] set
   `FILE_MANAGER=YES` and `WIRELESS_UPDATE=NO`. Remove any old FILE_KEY
   entry. It is ignored. Eject the card, boot and use `D2:>TOOLS>PICOUPD`
   to install the newer update. Never install the same version twice.
3. Close Atari files. Run `D2:>COMMS>WIFISYNC` for automatic sharing or
   `D2:>COMMS>PCSYNC` and press **W** for sharing. Both show the local IP
   on launch or when DHCP assigns it. Wait for READY.
4. Open PicoSIO-WiFi.exe under D:\downloads, enter the displayed IPv4
   address and click **Connect**. Transfer, backup and verification controls are enabled only after the Atari reports `SYNC READY`; every operation rechecks that state. If sharing is closed, reconnect after restarting PCSYNC or WIFISYNC. Use a trusted private LAN only. Any host
   on the Pico's private IPv4 subnet can connect on TCP 2350 while sharing
   is open. Transfers are unauthenticated and unencrypted. Never forward
   the port. Press SELECT when finished.
5. The Local PC pane scans `D:\downloads` at startup and refreshes every two seconds while idle. Use **Refresh local** or **F5** without connecting to the Pico. Filter the local list by **All files**, `*.com`, `*.xex` or `*.mid` (case-insensitive). Filters do not affect overwrite protection.
6. Double-click remote directories. Use Upload or Download for selected
   files. D1 and D8 are read-only. A changed D2, D3 or D4 upload requests
   installation and an Atari cold start. Keep both devices powered.
   After boot, restart sync and use **Verify installed**.
7. Reads, identical overwrites and SD MIDI or TRANSFER copies keep the Atari
   running. SELECT exits when idle. SD UPDATE still needs explicit firmware
   permission and a separate PICOUPD installation. WIFISYNC uses the same
   foreground maintenance handshake as PCSYNC, without the W key.

If acknowledgement is lost, check the Atari before repeating an operation.
Do not reset during installation. A pending or recovery status blocks new
writes. Use the backed-up image if recovery is required.

### Shared DEC-style VGA font (0.7.28 trial)

[TERM80 and music console font previews / test instructions](PICO/experimental/VGA728/README.md) · [Download the combined 0.7.28 kit](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/vga-font.yml)

The [shared font source](PICO/fonts/README.md) uses original VT100-style 7 × 9 dot-matrix artwork and a simulated dot stretcher adapted to 8 × 16 VGA cells. New VGA applications share this bitmap. 0.7.28 preserves the 0.7.27 music and VT102 features, screen geometry and existing Atari clients.

### VGAMULTI 0.7.34 · split percussion

[Installation and drum test](PICO/experimental/VGA734/README.md) · [Build and download](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/vga-sc55.yml)

The RD-6 plays one selected drum on channel 10. Other percussion goes to the SC-55 rhythm part on channel 16. Keep the 0.7.33 Atari client. Use DRUMS.MID to check each output.

![Drum routing](PICO/experimental/VGA734/preview.png)

### VGAMULTI 0.7.33 · automatic Yamaha selection and random playlists

[Installation and controls](PICO/experimental/VGA733/README.md) · [Firmware and matching Atari client](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/vga-sc55.yml)

VGAMULTI starts in All 12 mode. The first matching source from the top of the table gets the EMT-10 on channel 1. If no direct match exists, the closest available voice is used. Other melodic sources go to the SC-55. Channel 10 stays with the RD-6. Press **R** then **P** for a visible shuffled playlist across the MIDI tree. Previous and Next follow the displayed rows.

![VGAMULTI random playlist and automatic routing](PICO/experimental/VGA733/preview.png)

### VGAMULTI and VGAMUSIC · equal odds per song and live instruments (0.7.32 trial)

[Build and installation](PICO/experimental/VGA732/README.md) · [Download the trial kit](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/vga-sc55.yml)

Press **R** then **P** for random play across /MIDI and its subfolders. Each eligible track has equal odds regardless of folder size. VGAMULTI now shows the live instrument beside each module and keeps the channel and patch numbers.

![VGAMULTI with instrument names](PICO/experimental/VGA732/preview.png)

### VGAMULTI · automatic SC-55 channel reservation (0.7.31 trial)

[Automatic SC-55 setup and wiring](PICO/experimental/VGASC55/README.md) · [Build and download](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/vga-sc55.yml)

On VGAMULTI launch, the Pico sends two Roland GS DT1 writes to disable SC-55 receive channels for parts 1 and 10, reserving physical channel 1 for Yamaha EMT-10 piano and channel 10 for RD-6 drums. The VGA status reports transmission, and routed playback waits for setup. The Yamaha is reserved exclusively for MIDI-file source channel 1 by default (EMT*); supported piano patches are translated to its native voices. The existing 0.7.30 executables remain compatible; factory SC-55 Device ID 17 and Rx SysEx ON are required.

### Global random play · VGAMUSIC and VGAMULTI (0.7.30 trial)

[Random playback, installation and test instructions](PICO/experimental/VGARANDOM/README.md) · [Build and download the matched kit](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/vga-random.yml)

With R enabled, Play and automatic advance choose a random nonempty folder anywhere in the supported SD MIDI tree, then a random track within that folder. Root and nested MIDI paths are included. The Pico performs an incremental search, avoiding the immediately previous track when another exists. Random runs until Stop; disable R for ordinary sequential playback.

### VGAMULTI · multi-module VGA MIDI jukebox (0.7.29 trial)

[VGAMULTI.COM, routing controls and wiring](PICO/experimental/VGAMULTI/README.md) · [Build and download](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/vga-multi.yml)

VGAMULTI combines the VGAMUSIC composite 16-channel meters with a VGA source-to-module routing table for the existing EMT-10, RD-6 and SC-55 rig. Automatic Piano/All 12 mapping, SC-55 preference, Yamaha reservation and mute policies run on the Pico. Edit patches while stopped. The shared VGA music console now uses white-on-blue status, selection and footer bars and blue section labels, in both VGAMULTI and VGAMUSIC.

| VGAMULTI | VGAMUSIC |
| --- | --- |
| ![Live channel routing and MIDI tracks](PICO/experimental/VGAMULTI/preview.png) | ![Updated blue VGAMUSIC console](PICO/experimental/VGAMULTI/music-preview.png) |

### VGAMUSIC · full-screen MIDI channel meters

[VGAMUSIC.COM and Pico 2 W firmware 0.7.27](PICO/experimental/VGAMUSIC/README.md) · [Build and download](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/vgamusic.yml)

The VGA monitor keeps the existing VGAPLAY browser and controls. Composite is dedicated to 16 segmented colour meters, numbered 01–16. The Pico plays the MIDI file, drives USB MIDI, updates the VGA clock and calculates each meter. The Atari reads the keyboard, controls track selection and displays the levels.

### VGAPLAY dual-screen MIDI jukebox (experimental)

[VGAPLAY.COM and Pico 2 W test instructions](PICO/experimental/VGAPLAY/README.md) · [Build and download the matched 0.7.25 kit](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/vgaplay.yml)

The Pico draws the track browser, playback options and clock on VGA. During playback the Atari draws 16 colour bars on composite from the strongest MIDI Note On velocity per channel since the last SIO poll. Keep VGAPLAY running. The original JUKEBOX and standard firmware build remain available separately.

| Pico VGA · 640 × 480 | Atari composite · 16 MIDI channels |
| --- | --- |
| ![VGA track browser](PICO/experimental/VGAPLAY/preview.png) | ![Atari channel peak visualiser](PICO/docs/images/vgaplay-composite.png) |

Simulated playback of AFTRGLOW.MID using example peak values. The VGA preview uses the firmware renderer. Composite colours are approximate.

### TERM80 and dual-screen mode (under development)

`TERM80.COM` lets you use the Atari keyboard for a Wi-Fi Telnet session while keeping the session controls on the Atari display. The Pico 2 W draws the terminal directly on a second monitor. Only keystrokes, commands and status updates travel over SIO.

| VGA monitor · Pico 2 W | Composite CRT · Atari XEGS |
| --- | --- |
| ![TERM80 showing Debian fastfetch output in colour on the VGA monitor](PICO/docs/images/term80-vga.webp) | ![Sony CRT showing the online session, Telnet host and SELECT control](PICO/docs/images/term80-crt.webp) |
| 80 × 25 text at 640 × 480 with eight ANSI colours | Host entry, connection status and keyboard controls |

These photos show the **0.7.22 development build** connected to a Raspberry Pi 3 Model B running Debian 13. The [0.7.23 test kit](PICO/experimental/VGA723/README.txt) includes keyboard responsiveness changes awaiting hardware testing. On VGA firmware 0.7.22 you can try [TERM80.COM](PICO/experimental/VGA723/TERM80.COM) on its own. The optional 0.7.23 firmware also requests immediate Telnet transmission and refreshes the terminal more often.


**0.7.26 VT102 terminal trial:** [features, limits and hardware test instructions](PICO/experimental/VGA726/README.md) · [Download the combined VGA terminal / VGAPLAY test kit](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/vga-terminal.yml). Adds DEC line graphics, scrolling margins, terminal replies, application arrow keys and video attributes on the Pico; existing TERM80/TERM30/SER80/SER30 clients remain compatible.

With the matching VGA test firmware and client installed, run `D2:>COMMS>TERM80`. Enter a host or `host:port` on the CRT and press **RETURN**, or press **RETURN** alone to use the host in `WIFI.CFG`. Press **SELECT** to disconnect and return to BW-DOS. For a single Atari display, use `TELNET80` below.

### TELNET80 hardware trial

Build with `Rebuild-2W.ps1 -FromScratch` and use the matching Pico 2 W firmware. Add just
`release/D2/COMMS/TELNET80.COM` to `D2:>COMMS` with the offline image manager.
Keep the Minimal boot image and the existing 40-column TELNET command.
Run `D2:>COMMS>TELNET80`, enter a host or host:port and press RETURN.
An empty entry uses WIFI.CFG. SELECT disconnects and restores the DOS display and keyboard.

The connection menu stays in 40 columns. The session uses ANTIC F at 320 × 200,
white on black, with 4 × 8 cells. The Pico advertises 80 × 25 when asked for
Telnet window size. Check with `stty size` on Linux (expected `25 80`).
Try `seq 1 100` for scrolling. If the server ignores negotiation, use
`stty rows 25 cols 80`. Use a trusted LAN. The client supports printable ASCII,
reverse video and a subset of ANSI cursor and erase commands.

WF1 action 11 selects wide mode. Reply byte 7 confirms width 80. While connected,
action 12 opts into packed updates on firmware 0.7.11. Older clients and firmware
can still exchange single blocks. Byte 6 counts pending line scrolls. Apply scrolls
first, even on an otherwise idle reply. Byte 5 is 0–49 for a raw 40-cell block,
255 for idle or 254 for packed runs. Each run contains a block number, first
character pair and pair count, followed by two glyphs per pair. Bit 6 of the
block number means fill with spaces and omit the glyph bytes. A 255 terminator
ends a short payload. No run crosses a block boundary.
Glyphs use ASCII minus 32 with bit 7 for reverse video. The Atari rotates display
list pointers and clears only recycled strips. Bursts may skip intermediate states
as the Pico coalesces output. Bursts of eight or more bytes hide the cursor for
275 ms after the last burst, respecting the server's cursor setting. Up to eight
isolated pairs or thirteen blank half-rows fit in one packet. A dense screen of
2,000 new non-space glyphs still needs 50 replies. The lower luminance and
revised glyphs target composite displays. Test on real hardware before judging
fringing, latency or sustained animation speed.

### Wi-Fi setup details

1. Save the [configuration template](PICO/firmware/wifi/WIFI.CFG.example) as `WIFI.CFG` on the **SD card root**, alongside `PICOHD.IMG`. Replace both `FILL` values with your SSID and password. Keep this file private.
2. Back up `PICOHD.IMG`, then open it in the **Windows PICOHD File Manager**. In the right pane, select **D2** and open **COMMS**.
3. Select `WIFI.COM` in the left pane and click **Copy to image**. The screenshot shows the file staged in `D2:>COMMS`, just before saving.

![PICOHD File Manager with WIFI.COM selected on the PC and staged in D2 COMMS. The status bar prompts you to save the image.](PICO/docs/images/wifi-com-install.webp)

4. Click **Save**. Wait for **Verified and saved** in the status bar. The backup filename appears beside it.

![PICOHD File Manager after saving WIFI.COM in D2 COMMS, with the verified save and backup filename visible at the bottom.](PICO/docs/images/wifi-com-saved.webp)

5. Safely eject the SD card. Reinsert the card with the Atari powered off. Boot BW-DOS and run `D2:>COMMS>WIFI` to check the connection and IP address.

## Windows PICOHD File Manager

**[Download PICOHD File Manager 1.0 for Windows x64 (ZIP)](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/releases/download/picohd-manager-v1.0/PICOHD-File-Manager-v1.0.zip)** · [Setup and shortcuts](PICO/docs/picohd-manager.md) · [Source](PICO/tools/picohd_windows.py) · [Windows builds](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/picohd-manager.yml)

Extract the ZIP and run `PICOHD-File-Manager.exe`. Open a local copy of `PICOHD.IMG` to exchange files with your PC, copy between drives, create folders, rename files and delete files. The portable app is unsigned and runs without Python or a Pico connection.

D1 stays read-only. Edits to D2–D4 stay in memory until saved. **Save As** creates a separate image. **Save** makes a verified backup before replacing the current image. Copies to the PC take effect immediately.

## PICOHD v003

[Build a new image from your offline backup](DISKS/README.md#v003--organised-bw-dos-commands). BW-DOS starts without switching to D2:>TOOLS. Install music software in D2:>MUSIC, Wi-Fi and terminal commands in D2:>COMMS, and utilities in D2:>TOOLS. Commands use .COM so you can type `D2:>MUSIC>JUKEBOX` or simply `JUKEBOX` from MUSIC. The original BW-DOS system remains on D1.

## MIDI Jukebox

[JUKEBOX.COM 2.3](PICO/docs/midi-jukebox.md) runs on firmware 0.7.18 and 0.7.19. Put songs in the physical SD directory `/MIDI` or one artist folder beneath it. Press F for folders, Up or minus for previous, Down or equals for next, and Return to open or play. Stop with Space before changing folders.

On 17 December 2026 the operator reported excellent tempo and timing on the XEGS with the SC-55 profile selected. The display showed RIDEONST.MID playing with channel 10 enabled.

![Proposed blue PICO UI screen with 16 MIDI meters, track selection, playback progress and keyboard shortcuts](PICO/docs/images/jukebox-v09-concept.png)

*JUKEBOX design reference.* [V0.9.4](PICO/docs/midi-jukebox.md) uses four device tabs, 16 segmented meters, six visible tracks and an outlined progress bar. Press **5** while stopped for General MIDI. Install **JUKEBOX.COM** in `D2:>MUSIC`.

[Shared PICO dashboard style and application coverage](PICO/docs/pico-panels.md)
### Connecting the XEGS, RD-6 and GAIA SH-01

![XEGS over SIO to Pico 2, USB-MIDI adapter to RD-6 MIDI IN, THRU to GAIA, and separate audio outputs to a mixer](PICO/docs/images/xegs-rd6-gaia-midi-audio.png)

Blue lines show data and MIDI. Orange lines show audio. Set the RD-6 to receive channel 10 and pass MIDI through to the GAIA. In JUKEBOX V0.9, **Space** stops playback, **D** toggles channel 10 for the entire chain and **P** plays the track.

The diagram’s “MUTE CH 10” label describes the intended result. The [GAIA GM Parts switch](https://support.roland.com/hc/en-us/articles/201973589-GAIA-SH-01-How-to-Turn-Off-the-GM-Parts) on system version 1.04 or later disables all GM parts together. Use it when you only want the GAIA synth engine alongside the RD-6.

## MIDI device profiles

[MIDIDEV.XEX and profile API](PICO/docs/midi-profiles.md) · [Seven device configurations](PICO/devices)

Experimental firmware 0.6.6 adds shared profile selection. Use keys 1–7 for GAIA SH-01, SC-55, FB-01, EMT-10, Axiom 25, MiniLab 3 and RD-6 respectively. RETURN requests identity and replaces the GAIA session cache. Only GAIA has an automatic match so far.

## PICO Bus 1.0

[6502 service reference and examples](PICO/docs/pico-bus.md) · [Native suite downloads](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/pico-ui.yml)

The shared library provides 42 named SIO calls for MIDI, USB-MIDI, PC sync and GAIA. PICOBUS.COM probes the services and demonstrates read-only background GAIA capture with keyboard control and validated replies. Use RETURN for capture, R for probes and ESC to leave. The capture replaces the previous GAIA session cache. Existing experimental 0.6.5 firmware is sufficient.

## Shared Atari interface and build tools

[PICO UI developer guide](PICO/docs/pico-ui.md) · [Windows suite builds](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/pico-ui.yml)

The shared 6502 UI library covers 15 full-screen tools and three DOS transfer programs. Install py65 once with `python -m pip install py65==1.2.0`, then run `powershell -File .\PICO\tools\build_gaia.ps1 -Suite` from the repository root to test and build all 18 programs.

## GAIA SH-01 workstation (experimental)

[GAIA development and commissioning guide](PICO/docs/gaia-studio.md) · [GAIA build workflow](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/gaia-studio.yml?query=branch%3Amain)

GAIAEDIT V0.4 adds active control highlighting and selective ADSR redraw; GAIALIB V0.1 archives/restores the 39 supported temporary parameters on SD-backed D4:; GAIASTUDIO V0.1 integrates these with keyboard, joystick and experimental mouse focus navigation. All require the verified 0.6.5 through 0.6.8 capability reply for edits. Full patch/user-memory restore and physical mouse testing are not yet supported. Build with `powershell -ExecutionPolicy Bypass -File .\\PICO\\tools\\build_gaia.ps1` (optional `-Firmware` or `-Sync`). Development now continues on `main`.

## Hardware and circuit diagram

```mermaid
flowchart LR
  A[Atari XL / XE / XEGS] -->|DATA OUT and COMMAND| L[3.3 V input protection]
  L -->|GP1 and GP2| P[Pico 2 W]
  P -->|GP0| B[74HCT244N]
  B -->|DATA IN| A
  P <-->|Wi-Fi · TCP 2350| W[Windows File Manager]
  P <-->|SPI0 · GP16 to GP19| D[microSD]
  P <-->|USB host| M[USB-MIDI interface]
```

The Pico 2 W uses UART0 for Atari SIO. The Windows client connects over the local Wi-Fi network while the Atari authorises sharing.

[Hardware wiring, physical pin numbers and electrical precautions](PICO/docs/hardware-wiring.md)

## New features

### Storage and BW-DOS integration

- Boot BW-DOS 1.5 from Pico microSD, including recovery boot and native PICOHD boot demonstrated on real hardware.
- Private PICOHD1 virtual hard disk (not APT/IDE+2): four 65,535-sector BW-DOS partitions in a 67,107,216-byte container (approximately 64 MiB).
- D1 SYSTEM protected, D2 DEV, D3 MUSIC, D4 WORK; optional removable ATR on D8.
- Legacy ATR floppy profile selected at cold boot with FLOPPY.CFG; standard SIO disk status, sector read/write and read-only geometry support, subject to media protection.
- Separate FAT32 MIDI, TRANSFER and UPDATE directories, independent of native BW-DOS partitions.
- Original BW-DOS master images preserved; central versioned disk library, build records and local generated image/backup storage.
- Native DOS command-line and directory access; DOSDRIVE can designate a tools directory without replacing the DOS kernel.

[Disk library](DISKS/README.md) · [Recovery BOOT.ATR](DISKS/BOOT.ATR) · [PICOHD design](PICO/docs/picohd-design.md) · [Image build record](DISKS/build-records/picohd-v001.json)

### MIDI playback and performance

- Native RP2350 USB-MIDI host input/output through a compatible USB-to-DIN adapter, independent of the Windows PC.
- Direct SD Standard MIDI File playback, tempo-aware track merging, song browsing and note/activity telemetry.
- MIDIPICO player: blue Atari display; SCALE.MID and CHORDS.MID playback demonstrated.
- MIDIMON.XEX V0.2: timestamped incoming events, queue status and dropped/malformed packet counters; basic MIDI reception demonstrated.
- PIANO.XEX: live channel 1 note/velocity forwarding to the GM sound module, including note release; working on hardware.
- AXIOM.XEX V0.1: experimental M-Audio Axiom 25 profile with all-channel voice forwarding, controller monitoring, drum pads, pitch bend, sustain and program changes; physical commissioning incomplete.
- AXREC.XEX V0.2: single-take RAM recording and playback, STOP/PLAY/REC, millisecond timing, up to 4096 events or ten minutes; source implemented.
- AXSTUDIO.XEX V0.3: controller/Atari loop toggle, SD MIDI browser, Open, Save New and confirmed Overwrite, SMF export and supported format 0/1 import; source implemented. Physical recording, looping and file-operation validation remains outstanding. No overdubbing or editable multitrack sequencer yet.

[MIDIMON](PICO/docs/midimon-bw.md) · [PIANO](PICO/docs/piano-bw.md) · [AXIOM](PICO/docs/axiom-bw.md) · [AXREC](PICO/docs/axiom-record.md) · [AXIOM Studio](PICO/docs/axiom-studio.md)

- **[JUKEBOX.COM V2.3](PICO/docs/midi-jukebox.md)** adds folder browsing and retains **5** for General MIDI while stopped, with shared profile 8 in MIDIDEV.COM. Requires firmware 0.7.9 for GM. Selection leaves synth settings intact. Stop with Space, toggle D and press P. OFF mutes channel 10 for the whole THRU chain. The JUKEBOX download includes RD6TEST.MID.
- **[JUKEBOX.XEX V0.7 profile test](PICO/docs/midi-jukebox.md)** on experimental 0.6.6 checks the shared configuration for GAIA SH-01, SC-55, FB-01 or EMT-10. Press 1–4 while stopped. Playback routing stays unchanged.
- **JUKEBOX.XEX V0.6 candidate:** ANTIC 2 native 40-column ROM font, blue background and border, GTIA player/missile four-colour 16-channel MIDI velocity visualiser, scrolling highlighted file list, Play/Stop/Next/Previous, shuffled playback and playlist repeat. Uses the existing FAT `/MIDI` library (up to 64 entries, 64 KiB per file); no firmware update required. V0.1/V0.2 confirmed on physical Atari; V0.4 playback reported excellent but meters white; V0.5 GTIA colour correction confirmed on the physical Atari XEGS on 15 December 2026; V0.6 retains it and defaults to five-second delayed skipping of incompatible files (hardware timing test pending). [V0.5.9 shared SysEx compatibility](PICO/docs/smf-059.md) extends V0.5.8 to AXIOM Studio; retains the 64 KiB limit; see the read-only MIDI checker. [Controls, build and commissioning](PICO/docs/midi-jukebox.md) · [Latest build workflow](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/midi-jukebox.yml).

### Windows development and file management

- Windows Wi-Fi File Manager 1.7 connects to the IPv4 address shown by PCSYNC or WIFISYNC.
- Browse, drag and drop, verify installed files or back up a partition.
- Native BW-DOS browsing and downloads for D1–D4 and optional D8 using validated file maps and CRC-checked sector reads.
- Experimental direct native D2–D4 file creation and overwrite in existing directories, including directory expansion; identical-file uploads skip filesystem modification.
- IMPORT2.COM V0.5 / EXPORT2.COM V0.2: Atari-side binary exchange between FAT TRANSFER and BW-DOS, solid-block progress and automatic Atari cold start after successful IMPORT2 transfers, explicit Y/[N] overwrite with RETURN defaulting to No. [Latest IMPORT2 build](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/import2.yml).
- XFERSYNC.COM: manual new-files-only import from TRANSFER, not background synchronization or changed-file replacement.
- REBOOT.COM starts the Atari OS again without restarting the Pico.
- Python CLI tools and packaged Windows executables.

[Windows transfer guide](PICO/docs/windows-transfer.md) · [IMPORT2/EXPORT2](PICO/atari/bwtools/transfer/README.md)

| Drive | Purpose | Windows access |
| --- | --- | --- |
| D1 | SYSTEM | Read-only |
| D2 | DEV | Experimental native create/overwrite |
| D3 | MUSIC | Experimental native create/overwrite |
| D4 | WORK | Experimental native create/overwrite |
| D8 | Removable ATR | Read-only |
| SD TRANSFER | FAT exchange | Upload/download, explicit overwrite |

Windows restrictions are separate from normal Atari DOS writes. D2–D4 transactions are limited to 512 changed sectors. Native mkdir, rename, delete, format and arbitrary mounted-image replacement are not implemented.

### Transaction safety, backup and recovery

- Exclusive read-to-stage lock handoff; normal SIO blocked during Windows maintenance.
- Allocation graph checks, protected-entry and boot-file checks, copy-on-write replacement allocation, exact original-sector and disk-identity validation.
- CRC-verified staging, old/new sector journal, per-sector sync/readback, fail-closed handling of invalid or torn sectors.
- PCSYNC.COM V1.3: foreground maintenance mode, SELECT cancellation, automatic journal installation and Atari cold start for changed uploads; identical files do not trigger reboot.
- Canonical ATR partition backup with CRC checks and SHA256; offline BW-DOS checker; independent installed-file byte comparison.
- Incomplete staging timeout and ABORT cleanup. V0.5.4 hardware tests verified eight candidate sectors unchanged, allocation graph valid and fresh staging available.
- Boot rollback of an armed journal. V0.5.5 controlled physical test restored all eight candidate sectors byte-for-byte after one synchronised metadata-sector change and Pico restart; probe absent, allocation graph valid.
- Opt-in rollback fault-injection utility for disposable media, disabled in current release.

**Experimental.** Back up the complete card before editing disk images. If confirmation is lost, check the installation status before retrying.

[PCSYNC](PICO/docs/pcsync-update.md) · [Wi-Fi setup](PICO/docs/wifi.md)

### Atari graphics demonstrations

- [KALEIDO V1.0](PICO/atari/demos/kaleido/README.md) — original native 6502 animated eight-way kaleidoscope, a tribute to Li-Chen Wang's 1976 Cromemco Dazzler program. GTIA nine-colour display, pause/reseed/exit, no firmware changes. Host instruction tests passed; hardware validation pending.

### Firmware updates and development infrastructure

- [PICOUPD.COM V0.3](PICOUPD/README.md) verifies the new Pico firmware version and reads D1 before automatically cold-starting the Atari. A single Y confirms both flashing and restart.
- PCSYNC-controlled Wi-Fi staging of ATARISIO.UPD to FAT UPDATE, followed by explicit Atari-side installation. No routine SD removal or programming cable required.
- Versioned firmware library, Pico SDK/CMake/Ninja build scripts, Python 6502 XEX generators, host tests, GitHub Actions firmware and Windows build artifacts.
- D2–D4 image writes use a journal. Fault injection is disabled in release builds.
- Original Atari-XE-Midi-Player repository remains frozen. All integration work belongs here.

[Firmware library](PICOUPD/README.md) · [Pico integration](PICO/README.md)

## Current status and roadmap

| Capability | Status |
| --- | --- |
| PICOHD boot and direct MIDI playback | Hardware demonstrated |
| MIDI Jukebox V0.5 | Real XEGS: ZIGGY.MID playing, multicoloured velocity bars and four-colour reference strip, clear ROM font, blue display and selected-track highlighting. |
| Basic MIDI reception and live piano | Hardware demonstrated |
| Wireless D2 installation | Demonstrated on 0.7.6 with the Windows 1.1 client |
| Staging timeout/ABORT and controlled armed-journal rollback | Hardware demonstrated |
| Native Telnet | 40 columns and experimental 80 × 25 |
| AXIOM extended performance, recording, loop and MIDI save/load | Source implemented; physical commissioning incomplete |
| RASTER Music Tracker MIDI adaptation, native sequencer, composition and overdubbing | Planned |

## Build a clean Pico 2 W release

From the repository in `D:\downloads\Atari-XE-XEGS-BW-DOS`, use PowerShell with Git, Python, Node.js, CMake, Ninja and the ARM toolchain available.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Rebuild-2W.ps1 -FromScratch
```

This creates a separate clean image with empty user volumes. Keep your populated card and backup. For an offline migration, use `-BaseImage D:\downloads\PICOHD.IMG` in place of `-FromScratch`.

## Tutor installation and GAIA keyboard

Download the [PICO UI suite](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/pico-ui.yml) and use the matching [experimental 0.6.8 Pico 2 firmware](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/gaia-studio.yml). Copy the included **TUTOR** directory to the SD root, preserving existing recordings. On v003 the tutor commands live in D2:>MUSIC.

- **/TUTOR** holds PTDEMO.MID and 13 CHD*.MID files. Piano Tutor uses D to play the demo from an empty take and S to save a new TAKE####.MID here. Chord Tutor uses D for the set and L for one chord.
- **/MIDI** remains the location for Jukebox, AXIOM and Song Tutor. Existing files are not moved automatically.
- **K** toggles a high-resolution 61-key C2–C7 reference in GAIAVIEW, GAIAEDIT, GAIALIB and GAIASTUD. The SH-01 hardware configuration remains 37 keys. The tutor views share the same five-octave layout.

## Pico Song Tutor V0.4

[SONGTUT.XEX](PICO/docs/song-tutor.md) — beginner public-domain melodies in a single octave (C3–A3), whole-song and phrase demonstrations, 320-pixel high-resolution 61-key keyboard, finger guidance and wait-for-note practice. Uses existing AXIOM transport, with separate demo MIDI files. V0.3 adds an A AUTO toggle (on by default) and a CIO-based DOS text-screen reset on ESC; hardware retest pending. **Real-hardware milestone, 15 December 2026:** SONGTUT V0.2 running on the Atari XEGS, showing the full labelled 37-key keyboard and completion of Ode to Joy, phrase 2 of 4 (step 7/7).

## Pico Chord Tutor V0.2

[CHORDTUT.XEX](PICO/docs/chord-tutor.md) — shares SONGTUT's high-resolution 61-key keyboard, automatic advancement, demonstration playback and clean DOS exit. Six white-key triads within C3–B3, three practice sets including C–G–Am–F, exact three-note hold/release scoring and right-hand fingering. Demo loading uses firmware 0.6.8. Hardware testing pending.


## Pico Piano Tutor V0.3

[PIANOTUT.XEX](PICO/docs/piano-tutor.md) — six beginner root-position chords, five-line treble staff, keyboard/finger positions, live channel-1 note matching with wrong-note names and octaves, record/replay/stop and new MIDI save using the AXIOM service with /TUTOR support in firmware 0.6.8. Candidate pending real-hardware commissioning.

## Historical PICOHD image v002

[Offline local image builder](DISKS/README.md#v002--consolidated-local-image-candidate) retains the existing four 65,535-sector partitions, rebuilds current Atari applications into D2:>TOOLS, extends D1 STARTUP.BAT for the tools working directory while keeping D1:>DOS command search, and preserves D3/D4. FAT32 /MIDI remains separate. D1 write protection is unchanged. On 15 December 2026 the Windows 11 build passed host validation: 31 XEX files in D2:>TOOLS, 11 optional files skipped for incompatible names, D3/D4 identical to v001, and the SD backup reported complete. [Actual v002 build record and SHA-256 inventory](DISKS/build-records/picohd-v002.json). Physical startup and on-card checksum remain to be explicitly verified.

## Real-hardware milestones

[Milestone gallery](PICO/docs/milestone-gallery.md) · [13 December checkpoint](PICO/docs/checkpoint-2026-12-13.md)


## Credits and related projects

### Atari 800 Emulator in a terminal or console

[Ivo van Poorten — AtariTerm](https://github.com/ivop/atariterm). GPL-2.0. A host-side Atari 800 emulator that renders its Atari display in a VT100/ANSI terminal or console.

### Ice-T XE - Telecommunications Software for the Atari 8-bit.

[Itay Chamiel — Ice-T](https://github.com/itaych/Ice-T). GPL-3.0. A historical reference for Atari terminal development.

### MIDI and development references

- [MIDIMuse / MIDIMON](https://github.com/ivop/midimuse/tree/master/software/midimon) — Ivo van Poorten; inspiration for the independent native monitor.
- [RASTER Music Tracker](https://github.com/raster-atari-org/RASTER-Music-Tracker) — future tracker adaptation reference.
- [pico_fatfs](https://github.com/elehobica/pico_fatfs) — SD/FAT integration.
- [ATasm](https://github.com/CycoPH/atasm) — assembler for the proposed Ice-T port.

## Original BW-DOS 1.5

BW-DOS is a disk operating system for 8-bit ATARI computers with at
least 16kB RAM, and at least one disk drive. It is designed to be
compatible with SpartaDOS and to use as little memory as possible.
BW-DOS does not use extended RAM or the RAM under OS-ROM of XL/XE
machines, so it is compatible with software which uses these memory
spaces, such as the popular Turbo Basic, and others.


Highlights:
- can be started from cartridges supporting executables files
- comes with manual pages for every command
- two command processors, one without internal commands but low MEMLO
- configurable drive to search for external commands
- recursive COPY/MOVE/DEL/SORTDIR/COMP commands
- powerful MOVE command to reorganize disks
- command FORMAT supports all known drives, including XF551 with 3.5 inch mod, 1050 Mini, ATR8000 etc.
- comes with MENU command for easy menu driven use
- comes with a handy text editor ED to edit batch files etc.
- powerful ramdisk RAMDISK.SYS supporting PORTB and Axlon extensions
- drivers for all common real-time clocks
- tool for listing, mounting, and unmountig partitions of APT compatible PBI devices

The ZIP archive contains all ATRs and the documentation. The archive name
contains the last revision date.

For list of all commands:

    MAN COMMANDS

For help of specific command e.g., DIR:

    MAN DIR

For list of short text for error codes:

    MAN ERRORS

The version 1.3 is the original version from 1995 by Jiri Bernasek
(BEWESOFT) Na Hrebenkach 42 150 00 Praha 5 Czech Republic.

This repository is dedicated to provide source code for BW-DOS and its tools.

The version 1.5 is the version that will be maintained in the future.

holgerjanz@abbuc.social

## BW DOS 1.5 Hardcover book is available:

BW-DOS 1.5 - Manual and History\
Holger Janz & Jiří Bernášek\
ISBN-10: 3565419989\
ISBN-13: 978-3565419982\
[Epubli](https://www.epubli.com/shop/bw-dos-1-5-9783565419982)\
[Amazon](https://amzn.eu/d/0c3VG5L2)
