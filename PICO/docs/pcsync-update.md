# PCSYNC 1.2 and remote firmware updates

These experimental builds require PCSYNC for remote firmware staging. Normal file transfers and the local SD card installation path retain their existing rules.

## First upgrade

Keep a verified backup. Extract the kit under `D:\downloads`. Launch the Windows manager with the supplied command file to keep temporary extraction under that folder. Use the offline PICOHD File Manager on a copy of your image to put `PCSYNC.COM` in `D2:>COMMS` and `PICOUPD.COM` in `D2:>TOOLS`. Keep the existing disk image and data.

Choose only the package for your hardware. Pico 2 uses 0.6.9. Pico 2 W with an existing compatible wireless installation uses 0.7.5. A blank Pico 2 W needs [factory setup](wifi.md) first. Never interchange packages. Use a strictly newer version.

Older firmware lacks the Pico-side check. The updated manager checks PCSYNC even on older boards that support SYNCSTATUS. If that command is unavailable, copy the correct ATARISIO.UPD directly to UPDATE on the physical SD card with power off and install locally with PICOUPD.

## Remote procedure

1. Close all Atari files and stop MIDI. Run `D2:>COMMS>PCSYNC`. Wait for READY.
2. For a Pico 2 use the serial COM port. For a Pico 2 W use a trusted private LAN with FILE_MANAGER=YES and WIRELESS_UPDATE=YES in root WIFI.CFG. Read the Pico address on the PCSYNC screen. Anyone on that private subnet can connect during sharing. Press W in PCSYNC to request wireless file access. Allow time to connect. WIFI alone cannot authorise updates.
3. In the Windows manager choose SD UPDATE and upload the matching ATARISIO.UPD. Keep PCSYNC running until the manager confirms staging. Never reset either device during a transfer or installation.
4. Press SELECT to leave PCSYNC. Run `D2:>TOOLS>PICOUPD`, check the version, and confirm with Y. PICOUPD 0.3 requests an Atari cold start after confirming the new firmware and D1 readiness. Restore WIRELESS_UPDATE=NO after use.

## If a session drops

The Pico accepts only READY with an Atari heartbeat less than ten seconds old. PC queries cannot renew it. The manager checks before upload, during longer transfers and before END. The Pico checks before opening the stage, during transfer and after flushing it, before replacing the previous file. An expired lease cancels the temporary upload. Wi-Fi also has a separate three-second application lease.

After a failure check the package version before installing anything. An old package may still be present. If the final response was lost, verify the outcome before retrying. For an SD or recovery error, inspect the card and backups before further writes. There is no automatic retry or remote flash command.
