# REBOOT.XEX

15-byte Atari binary load file. Loads JMP $E477 (COLDSV, OS cold-start vector) at $4000 and sets RUNAD ($02E0). Invokes the Atari operating system cold boot, not a physical power cycle or a Pico reset. No firmware dependencies. Normal OS boot configuration applies (including BASIC/cartridge selection).

Save work and close files before executing from BW-DOS. Never use REBOOT.XEX as a substitute for the joint Pico/Atari cold power cycle required by a pending PICOHD write transaction; SIO may be locked in that state and the executable cannot necessarily be loaded. Do not use during active serial transfers.

Build: python PICO/atari/bwtools/reboot/build_reboot.py build-pc-053/ATARI/REBOOT.XEX

Install via the existing SD TRANSFER / IMPORT2 path while the disk is idle. Run REBOOT.XEX from its installed directory. The program immediately cold-starts without prompting. Hardware validation pending.

Reference: https://www.atariarchives.org/mapping/appendix12.php

See the [Windows transfer guide](../../../docs/windows-transfer.md) for the mandatory joint cold power-cycle procedure and distinction between ordinary FAT32 transfers and native PICOHD transactions.
