# 0.5.2 D4 staged-write commissioning candidate

> Historical engineering notes. Use the [Wi-Fi guide](wifi.md) for the current release.

Build on validated 0.5.0 read-only hardware and CI-passing 0.5.1. The host
plans a BW-DOS file-level insertion or replacement and packages old/new
sector images, including the new file data. This is a private FAT32
staging file, not a separate raw XEX plus on-Pico filesystem allocator.
The Pico automatically creates /TEMP and receives HDPART.TMP, reads the
closed file back and checks size/CRC32, validates the old sector images,
then renames to HDWRITE.PND. No image writes during transfer.
The existing /TRANSFER, /MIDI and /UPDATE services are unchanged.

Cold power-cycle Pico AND Atari after staging. Before SIO disk access,
the Pico renames the pending transaction to HDWRITE.JRN and applies it,
checking each sector after a sync. A restart with an armed journal tries
to roll back. Torn or inconsistent data blocks mounting. Journal deletion
is not a guarantee against all FAT/SD power-loss failures. Never remove
or rename a journal manually or downgrade with an unresolved transaction.
Old 0.5.1 UPDATE journals are recognized; never stage two transactions.

D4 only, 256-byte data sectors, existing directories, at most 512 changed
sectors per transaction. D1/D2/D3 remain read-only from Windows. The
experimental build switch defaults OFF. No mkdir/rename/delete yet.
Back up the selected volume first; validate offline copies using BW-DOS
CHKDSK and Altirra. Keep Atari idle with all files closed throughout PC
operations. No claim of physical recovery testing is made by CI.

Do not expand to D2/D3 until D4 creation, replacement, stale preflight,
disk-full and controlled interruption/recovery have been verified.
D1 requires separate explicit maintenance design.
