# PCSYNC 1.2 and remote firmware updates

These experimental builds require PCSYNC for remote firmware staging. Normal file transfers and the local SD card installation path retain their existing rules.

## First upgrade

Keep a verified backup. Extract the kit under `D:\downloads`. Launch the Windows manager with the supplied command file to keep temporary extraction under that folder. Use the offline PICOHD File Manager on a copy of your image to put `PCSYNC.COM` in `D2:>COMMS` and `PICOUPD.COM` in `D2:>TOOLS`. Keep the existing disk image and data.

Use only a strictly newer Pico 2 W package. A blank board needs [factory setup](wifi.md) first.

Older firmware lacks the Pico-side check. The updated manager checks PCSYNC even on older boards that support SYNCSTATUS. If that command is unavailable, copy the correct ATARISIO.UPD directly to UPDATE on the physical SD card with power off and install locally with PICOUPD.

## Remote procedure

1. Close all Atari files and stop MIDI. Run `D2:>COMMS>PCSYNC`. Wait for READY.
2. Use a trusted private LAN with FILE_MANAGER=YES and WIRELESS_UPDATE=YES in root WIFI.CFG. Read the Pico address on the PCSYNC screen. Anyone on that private subnet can connect during sharing. Press W in PCSYNC to request wireless file access. Allow time to connect. WIFI alone cannot authorise updates.
3. In the Windows manager choose SD UPDATE and upload the matching ATARISIO.UPD. Keep PCSYNC running until the manager confirms staging. Never reset either device during a transfer or installation.
4. Press SELECT to leave PCSYNC. Run `D2:>TOOLS>PICOUPD`, check the version, and confirm with Y. PICOUPD 0.3 requests an Atari cold start after confirming the new firmware and D1 readiness. Restore WIRELESS_UPDATE=NO after use.

## If a session drops

The Pico accepts only READY with an Atari heartbeat less than ten seconds old. PC queries cannot renew it. The manager checks before upload, during longer transfers and before END. The Pico checks before opening the stage, during transfer and after flushing it, before replacing the previous file. An expired lease cancels the temporary upload. Wi-Fi also has a separate three-second application lease.

After a failure check the package version before installing anything. An old package may still be present. If the final response was lost, verify the outcome before retrying. For an SD or recovery error, inspect the card and backups before further writes. There is no automatic retry or remote flash command.

## PUT or PUTR reports ERR STAGE

The Pico failed to create a temporary file before accepting package data. PUTR permits replacement of ATARISIO.UPD only after transfer checks pass. It does not grant permission to overwrite an existing temporary file.

Exit sharing with SELECT when idle. With power off, remove the physical SD card and back it up. Inspect UPDATE, including hidden files. If SERPART.TMP is a leftover regular file, move it to the PC for safekeeping. Leave SERPART.BAK and ATARISIO.UPD intact. If a backup file is present, resolve recovery before attempting another update. Check free space and write protection. Do not start PICOUPD on the assumption that a failed upload succeeded.

The VGAPLAY 0.7.25 build tries UPD00001.TMP through UPD00003.TMP only when FatFs reports that a staging name already exists. It never truncates those files. Other failures return the FatFs result and path. To install this fix on a board that cannot stage via Wi-Fi, use a backed-up card and copy the newer verified package directly to UPDATE/ATARISIO.UPD with power off. Keep a PC copy of the preceding package. Reinsert the card and check the proposed version in PICOUPD before confirming.
