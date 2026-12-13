# Recovery updater boot disk

The original protected DISKS/BOOT.ATR booted on the operator's real Atari, showing BWDOS15A and 24 free sectors. The hard-drive firmware is not yet confirmed installed. Build a separate local 720x128 recovery ATR with PICOUPD.XEX, retaining the original DOS files and boot map.

From the repository root (v001 source-and-tools package must already be extracted):

```powershell
python .\PICO\tools\build_recovery_boot.py .\DISKS\BOOT.ATR .\PICO\atari\build-bw-local\PICOUPD.XEX .\DISKS\staging\BOOT-UPD.ATR
```

The generator checks the exact original Git blob and v001 updater SHA256, preserves the original files, validates the new bitmap/maps and executable readback, and refuses overwrite. Expected volume BWUPD15, 8 free sectors, 92,176 bytes. Actual local build and physical execution are pending. No modified DOS disk is published.

Use a spare FAT32 card, retaining the original SD and update package backups. With power off copy BOOT-UPD.ATR to the card root as BOOT.ATR, and the reviewed embedded 0.4.1 package to UPDATE/ATARISIO.UPD. Leave PICOHD.IMG off the recovery card during commissioning. Boot and enter DIR, then PICOUPD.XEX at D1:. Record the preflight/version screen before confirming flash. Only use when the installed firmware is older and preflight accepts the candidate. Keep original recovery media and A/B recovery options. New hard-drive boot remains untested.
