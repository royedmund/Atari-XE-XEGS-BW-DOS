# PICOHD v004 for BW-DOS 1.5

This experimental image adds a resident search path for standalone commands on the standard XBW15.DOS supplied with the project. The boot file is D1:>STARTUP.BAT. It contains five ATASCII records.

```text
MAN HELP
PATH.SYS D1:>DOS;D2:>TOOLS;D2:>MUSIC;D2:>COMMS
CLOCK.SYS ON
TIMESYNC
DARK
```

PATH.SYS lives in D1:>DOS. It checks the kernel signature and hooks the external command dispatcher in RAM at $0D9B. It reserves two pages plus alignment below the new MEMLO and chains DOSINI. The driver tries the listed folders in order with read-only opens. It leaves internal commands, explicit paths, drive-qualified commands and batch invocation to BW-DOS. A miss falls back to normal DOS lookup. Only single-level D1–D9 directory names of one to eight uppercase letters or digits are supported. Keep the entire line within 64 characters. Cold boot to reload a changed list.

CLOCK.SYS provides the software clock. TIMESYNC requests the Pico clock once at startup. Allow about 30 seconds if the network is unavailable. A Wi-Fi failure does not require a firmware update to boot. With firmware 0.7.2 use TIMEZONE=Australia/Sydney in the existing SD root WIFI.CFG. DARK applies soft white on black. Run DARK again for blue.

## Installation and recovery

Keep a complete offline backup. The image replaces all four virtual drives. It does not merge files from a card. Compare the intended base with your own backup before installation. With the Atari and Pico off, use a PC card reader to replace only PICOHD.IMG at the card root. Keep WIFI.CFG, MIDI, TUTOR and the remaining SD files. Safely eject and cold boot. No firmware files are included.

At the D1 prompt try JUKEBOX, IPCONFIG and DARK. If the path is unavailable, try explicit paths such as D2:>TOOLS>DARK. To roll back, power off and restore the original PICOHD.IMG from the offline backup.

## Rebuild from your own copy

Run from the repository root with Python and Node installed. Supply a backed-up v003 image with the original MAN HELP startup and a new output directory. This separate builder leaves the normal 2 W build and source image alone.

```powershell
python -B .\build_path_image.py D:\downloads\PICOHD.IMG D:\downloads\PICOHD-v004
```

The rebuilt image is in the output SD directory. D3 and D4 are checked byte for byte against that input. The output manifest identifies the input and partition hashes. To test the dispatcher with py65 installed, set BW_IMAGE to the new image path and run python -B PICO/tests/test_bw_path.py. The test runs the BW-DOS dispatcher, PATH.SYS and CLOCK.SYS using simulated CIO and SIO. With a supplied image it also executes TIMESYNC and DARK. This does not replace a physical boot test.
