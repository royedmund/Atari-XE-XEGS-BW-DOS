# V0.5.1 development — safe native writes

> Historical engineering notes. Use the [Wi-Fi guide](wifi.md) for the current release.

First milestone: host-only writer and partition backup, using working V0.5.0 protocol. Reference: BW-DOS 1.5 Manual and History, Disk Format printed pp.121–126. The writer creates a sector overlay in memory; it does not write live disks. It rejects unsupported formats, cross-links, orphan allocations, protected entries, boot-file replacement and insufficient free space. Replacements allocate new sectors before freeing old ones. Supports existing directory paths and expansion; no mkdir/delete yet. Tests use unchanged upstream images and must be followed by Altirra/BW-DOS CHKDSK on disposable copies. This is not permission to redistribute altered upstream DOS files.

See the [Windows transfer guide](windows-transfer.md) for current tools.

Offline check: python PICO/tools/bwdos_check.py D4-BACKUP.ATR
Offline candidate: python PICO/tools/bwdos_check.py D4-BACKUP.ATR --put PICOBUS.COM --directory TRANSFER --output D4-TEST.ATR --overwrite
Use a new output filename; input is never modified. Verify with Altirra and CHKDSK before using any live writer.

Live transaction work is a separate gate: journal old and new sectors, bind to disk identity and geometry, sync journal before image writes, verify every sector, recover at boot before exposing disk, keep Atari powered off/reset during mutation and require cold reboot. D4 first, then D2/D3, D1 last. Keep legacy SD transfer. Do not install a live write firmware before tests and recovery checks pass.

## D4 staged-write candidate

The initial safe workflow is cold-boot application, not live mutation. Windows calculates a checked sector overlay, stages a CRC-verified patch over the PC link to a private UPDATE/HDWRITE.PND (not legacy TRANSFER), and locks SIO until a cold restart. Pico validates the pending patch against exact original boot metadata and every old sector before any mutation. It renames the complete patch to HDWRITE.JRN before applying, syncs and reads back each sector, then removes the journal. If a reboot finds an armed journal, it tries to roll back using old sectors; if the journal or current sectors cannot be verified, it refuses to expose the disks. SD/FAT power-loss behaviour is not atomic; a torn sector or damaged journal requires recovery from backup. Do not downgrade while either file exists. Do not remove/rename the journal casually.

Host parser checks the complete allocation graph and preserves the reserved final sector seen on both upstream disks. File creation/replacement and directory expansion are implemented; mkdir/rename/delete are not. D4 only, PICOHD 256-byte sectors, maximum 512 changed sectors per transaction (smaller batches). All other partitions remain read-only from Windows; D1 system protection unchanged. Existing Atari writes unaffected outside maintenance sessions.

Build switch: -ExperimentalHDWrite. Default OFF. CI builds a clearly marked experimental 0.5.1 candidate for tests, not a release. Do not install this candidate on the only working SD image: first use offline copies in Altirra and BW-DOS CHKDSK; then validate interruption/recovery on a backed-up disposable image. No guarantee of recovery from physical SD failure. A staged upload is not yet a committed file. After staging, cold restart BOTH Pico and Atari (not just DOS reset), then browse and verify. Use independent power or normal joint cold power cycle; never access Atari disks after staging until restart.
