# 0.5.3 D4 validation diagnostic candidate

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

Build: powershell -ExecutionPolicy Bypass -File PICO/tools/build_pc_suite.ps1 -Minor 5 -Patch 3 -BuildDir build-pc-053 -ExperimentalHDWrite -WindowsExe
Deploy only after CI and local build pass. Retry with small fresh file
on backed-up disposable D4, inspect exact END error or HD PENDING,
then cold restart both and verify installed file. Keep original backups.
