# 0.5.3 D4 validation diagnostic candidate

> Historical engineering notes. Use the [Wi-Fi guide](wifi.md) for the current release.

First physical 0.5.2 D4 upload (AXREC.XEX) reached END but reported ERR PATCH.
The transaction was rejected before arming. Do not assume successful write.
0.5.3 separates staged-file CRC failure from header/record, geometry,
disk-identity and stale-sector errors. Moves validator/FatFs work buffers
to static core-0 storage to reduce stack pressure. Neither issue has yet
been established as the physical root cause. No validation rule removed.

The new host transfers ownership directly from HDBEGIN 4 to PUT HDPATCH,
rather than releasing the read lock between planning and upload. Requires
HDLOCKCAP. Old firmware can still browse and use legacy TRANSFER. D4 only,
cold restart still required, no journal bypass. Keep verified backups.
Do not flash if HDSTATUS is HD PENDING or HD RECOVERY.

[Current build instructions](../../README.md#build-a-clean-pico-2-w-release)
Deploy only after CI and local build pass. Retry with small fresh file
on backed-up disposable D4, inspect exact END error or HD PENDING,
then cold restart both and verify installed file. Keep original backups.

The updated firmware requires the read-to-stage handoff for HDPATCH. Old GUI clients remain usable for read-only browsing and legacy TRANSFER only; use File Manager 0.4.3 (or compatible 0.4.2) for D4 writes. Linux CI runs the production C transaction validator with emulated FatFs against Python-generated patches, including invalid CRCs, stale sectors, cold-boot apply and rollback. This is not a physical SD test.

## Operator warning — V0.4.3 completion dialogues

See the [current Windows transfer guide](windows-transfer.md) for the full limitations and required cold restart. **Staging completed successfully is not installation.** Cold power-cycle both devices after an accepted native D4 change, before normal disk access. Do not run REBOOT.XEX or press RESET as a substitute; neither resets the independently powered Pico. Ordinary FAT32 TRANSFER uploads, browsing, downloads, backups and verification do not require a reboot. After restart verify the installed file byte-for-byte. Do not proceed on HD RECOVERY; preserve journals and backups. Automatic restart is not implemented. CI passed for 54749f1; physical recovery remains unverified.
