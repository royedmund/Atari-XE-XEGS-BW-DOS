# V0.5.1 development — safe native writes

First milestone: host-only writer and serial partition backup, using working V0.5.0 protocol. Reference: BW-DOS 1.5 Manual and History, Disk Format printed pp.121–126. The writer creates a sector overlay in memory; it does not write live disks. It rejects unsupported formats, cross-links, orphan allocations, protected entries, boot-file replacement and insufficient free space. Replacements allocate new sectors before freeing old ones. Supports existing directory paths and expansion; no mkdir/delete yet. Tests use unchanged upstream images and must be followed by Altirra/BW-DOS CHKDSK on disposable copies. This is not permission to redistribute altered upstream DOS files.

Backup: close Windows manager, leave Atari idle, run python PICO/tools/pc_backup.py COM12 4 D4-BACKUP.ATR . The backup reads each sector with CRC32 and creates a canonical ATR, not a byte-identical full PICOHD container. Keep all files closed on Atari during the session. A 16 MiB partition may take well over an hour at the current hex protocol. Keep the original SD backup. No firmware update required for backup.

Offline check: python PICO/tools/bwdos_check.py D4-BACKUP.ATR
Offline candidate: python PICO/tools/bwdos_check.py D4-BACKUP.ATR --put build-pc-050/ATARI/PCSTAT.XEX --directory TRANSFER --output D4-TEST.ATR --overwrite
Use a new output filename; input is never modified. Verify with Altirra and CHKDSK before using any live writer.

Live transaction work is a separate gate: journal old and new sectors, bind to disk identity and geometry, sync journal before image writes, verify every sector, recover at boot before exposing disk, keep Atari powered off/reset during mutation and require cold reboot. D4 first, then D2/D3, D1 last. Keep legacy SD transfer. Do not install a live write firmware before tests and recovery checks pass.
