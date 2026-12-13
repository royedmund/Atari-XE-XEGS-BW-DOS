# PICOUPD — Pico firmware update library

All new firmware update packages for the PICO MIDI BW experiment belong here, in versioned directories. Do not use or modify the frozen Atari-XE-Midi-Player repository.

## Current candidate

BW V0.1.0 / embedded version 0.4.1 is the first PICOHD firmware candidate. Source exists; SDK compilation, binary verification and physical commissioning are pending. No ATARISIO.UPD or UF2 has been generated or published in this checkpoint.

| Directory | Purpose |
|---|---|
| 0.4.1/ | First PICOHD candidate; build record and future update package |
| archive/ | Local copies of superseded updates |
| README.md | Update procedure and release policy |

Each future version gets a separate directory containing ATARISIO.UPD, a manifest recording source commit, embedded version, build options and SHA-256, and the commissioning status. Keep previous versions; never overwrite a released package. Only commit a binary after checking its build provenance and package contents; distinguish experimental from hardware-tested releases. Do not downgrade using PICOUPD: embedded firmware version must strictly exceed the installed version.

## Generate first package after successful build and review

From the repository root, after compiling the updater with the documented PICOHD settings and verifying the embedded version with picotool:

```powershell
python .\PICO\tools\package_update.py .\build-picohd-001\atari_sio_updater.bin .\PICOUPD\0.4.1\ATARISIO.UPD
Get-FileHash .\PICOUPD\0.4.1\ATARISIO.UPD -Algorithm SHA256
```

The package generator overwrites its output, so first check that the destination does not exist. Retain the existing working recovery media and confirm that the installed updater supports A/B updates and accepts a strictly higher embedded version. Do not flash before review.

## SD card deployment

PICOUPD is the repository library only. The firmware reads exactly 0:/UPDATE/ATARISIO.UPD on FAT32, and PICOUPD.XEX is the Atari-side application. Copy only the selected, reviewed update package into the SD card UPDATE directory as ATARISIO.UPD. Do not rename the runtime directory to PICOUPD. Start the update with the currently working Atari boot environment and updater utility; the new PICOHD image cannot be booted by the old firmware.

With PICOHD support enabled, the new firmware prefers a valid root PICOHD.IMG, presenting SYSTEM as D1 and other partitions as D2-D4. A root FLOPPY.CFG selects legacy ATR mode at cold start. If PICOHD.IMG is absent, legacy root ATRs are used. A present but invalid hard image is rejected; no automatic fallback in that case. D8 is optional DISKS/D8.ATR. Keep known-good BOOT.ATR and recovery instructions available.

See [commissioning](../PICO/docs/picohd-commissioning.md) and [disk library](../DISKS/README.md).

## Atari updater utility

[Utility v0.2](utility-v0.2/README.md) adds live flash percentage without changing the firmware. The operator reported successful flash; physical hard-drive boot and version readback are still pending.

## Next candidate: 0.4.2

Optional native MIDI receive service for PICOHD. Build and test instructions: [MIDIMON BW](../PICO/docs/midimon-bw.md). Source candidate only; no new update binary published.
