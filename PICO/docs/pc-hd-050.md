# V0.5.0 alpha 1 — native drive browsing (read-only)

V0.4.9 is the physical commissioning baseline. This candidate adds direct D1–D4 and optional D8 browsing and file downloads, keeping the existing SD TRANSFER workflow and native IMPORT2/EXPORT2 intact. No write/rename/delete/format or sector-write API. Windows decodes SpartaDOS-compatible file maps and 23-byte directories; firmware merely reads validated mounted ATR sectors, not arbitrary SD files. Format reference: https://atari.fox-1.nl/disk-formats-explained/ . Verify actual BW-DOS images in CI and on hardware.

Protocol 2 remains. HDBEGIN unit -> GEOM sectors sector_size; HDREAD sector -> SECTOR hex CRC32; HDEND -> OK. Session excludes SIO access and other serial operations, expires after 10 seconds of inactivity, ABORT releases it. Keep Atari idle at DOS prompt (close all files, stop MIDI and updater); do not access disks while browsing/downloading. No background filesystem changes. Each operation opens a fresh read-only session. Any interrupted session expires automatically. The parser checks map bounds, chain cycles, previous pointers, lengths, duplicate sectors and sector CRCs. Unsupported filesystems fail closed. Downloads are staged on the PC.

Build: powershell -ExecutionPolicy Bypass -File PICO/tools/build_pc_suite.ps1 -Minor 5 -Patch 0 -BuildDir build-pc-050
After CI, local compilation, and package checks: python PICO/tools/pc_upload.py COM12 build-pc-050/UPDATE/ATARISIO.UPD --area UPDATE --overwrite
Use PICOUPD on Atari to explicitly install V0.5.0 and reboot. Launch python PICO/tools/pc_fileman.py. Select D2 and navigate using double-click and Up folder; download a known file and compare its hash against a trusted original. Select SD TRANSFER to access the legacy transfer path.

No direct writes in this alpha. Next: image backup/export, native writer verified on cloned images, exclusive ownership and Atari DOS cache reset/reboot before releasing changes, then enable uploads to D2–D4 only. D1 remains protected. Never directly edit a live mounted image behind BW-DOS.
