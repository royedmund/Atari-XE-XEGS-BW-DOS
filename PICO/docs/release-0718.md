# Pico 2 W 0.7.18 and the BW-DOS application suite

The December 2026 build includes 40 BW-DOS commands in D2, with 17 in MUSIC, 13 in COMMS and 10 in TOOLS. See the [application hashes](../../DISKS/build-records/picohd-0718.json). The recorded image was built over W716. D1, D3 and D4 were preserved byte for byte. A fresh master build produces the same application bytes but timestamps and volume contents can change the whole-image hash.

## Rebuild

Run from the repository root with Python 3.12 and Node.js. On Windows keep the checkout, temporary directory and output below D:/downloads. Choose a new output directory for every run.

```powershell
python rebuild_2w.py --from-scratch --image-only D:/downloads/PicoBuild/HD718
```

For the full firmware build use the existing Pico toolchain and omit `--image-only`. The updater uses the pinned pico_fatfs driver. CMake prepares an instrumented copy in the build directory for the raw D1 read check. The original dependency stays clean.

## Install and recover

Back up the current physical SD card first. A clean image replaces all four drives. To keep your data, transfer just the changed applications from D2/MUSIC using PCSYNC. Complete pending recovery before replacing any image. Preserve WIFI.CFG and the SD MIDI and TUTOR directories. Install firmware separately using PICOUPD if required. Leave power on until the restart finishes.

Check SDCHECK on the Atari, then run DIR. Use PCSYNC and press W when prompted. Wait for FILE MANAGER ACTIVE before connecting from the trusted LAN on TCP 2350. Check D1 read access, D2–D4 staged writes, the restart and installed file verification. D1 remains protected. The Windows Wi-Fi manager 1.5 remembers the last successful address in PicoSIO-WiFi.ini beside the executable. The offline image manager 1.1 shares the file list navigation and styling.

## Navigation

Up or minus selects the previous item. Down or equals selects the next. In both Windows managers these shortcuts only apply inside lists. GAIA editors use less-than and greater-than or left and right arrows for values. AXIOM Studio pages in the file browser. Tutors move by lesson, phrase or chord. RMT-MIDI moves by row. Terminal input, note keys and confirmation prompts keep their own meanings.

## Later MIDI routing work

The following is planned. This release does not split MIDI output across devices.

- Yamaha EMT-10 percussive voices — Piano 1, Piano 2, Electric Piano 1, Electric Piano 2, Harpsichord and Guitar.
- Yamaha EMT-10 sustained voices — Strings, Brass and Choir.
- Yamaha EMT-10 bass voices — Upright Bass, Electric Bass and Slap Bass.
- Behringer RD-6 — drums on MIDI channel 10.
- Roland SC-55 — remaining instruments.

Before implementation, confirm independent output paths, program assignments and how to avoid doubling notes on the SC-55. Verify note-off, sustain, program changes and all-notes-off at track changes.
