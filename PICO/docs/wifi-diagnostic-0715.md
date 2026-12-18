# Experimental Pico 2 W 0.7.15 Wi-Fi diagnostic

This branch is based on **0.7.13**, not the 0.7.14 nested MIDI browser.
Do not use this candidate as the standard firmware until physical XEGS testing
passes. The cause of the observed Error 144 is not established.

- Initialise CYW43 once per boot, disable the station on exit, and close file
  sharing/Telnet/NTP/FTP first. No background network application is started.
- Retry missing configuration or failed initialisation; don't restart an
  in-flight join on every R. Automatic retry interval is 25 seconds.
- An aligned 512-byte block inside D1 is sampled before radio start, while connected during a status
  request, and after explicit exit. No extra disk read on implicit shutdown,
  and skip probing while PC file operations are active. No forced unmount,
  remount, write, or file-handle error clearing.
- The shared disk read code remembers the last failed seek/read in RAM.
- PCSYNC attempts cancellation via SELECT even after a link response failed.
  Do not release an unconfirmed maintenance lock or power off during installation.

## Commissioning
Use a separate backed-up SD card if possible. Power off before copying
ATARISIO.UPD to the SD UPDATE folder. Boot cold and run PICOUPD from D2:>TOOLS
before any Wi-Fi application. Check version 0.7.15. Do not use the factory UF2
or partition UF2 for a routine update. Copy WIFIDIAG.COM offline to D2:>COMMS
on a backup image (or use previously tested serial transfer with Wi-Fi off).
Retain existing PCSYNC.COM until the read-only tests pass.

1. Check DIR D1:, D2:, D3:, D4: after boot.
2. Run WIFIDIAG, wait for CONNECTED, then ESC. Photograph the RAM-resident
   diagnostic display before pressing a key.
3. Check the directories again. Stop at any failure. Do not attempt writes or
   repeat the test on a failing card.
4. Repeat three times, then run WIFI with an unavailable network and retry/exit.
5. Only after read-only tests pass, try PCSYNC and Windows connection/listing.
   Use SELECT to cancel; verify directories. No upload during the diagnostic.
6. Reconfirm existing D1 write protection and byte-for-byte D2–D4 transfer
   tests on a disposable image before promoting any release.

Hex result: 00 success; 40 OR FatFs FRESULT = seek failure, 80 OR FatFs FRESULT
= read failure; FC short read; FD D1 not mounted/invalid sector; FF unsampled.
LAST retains most recent seek/read failure (zero means none recorded).
For example 81 is FR_DISK_ERR reading the image. A successful probe tests one aligned block (not a cached 128-byte Atari sector)
, not the entire image. If firmware hangs before a result, report that.
A cold power cycle resets diagnostics. No data writes are needed for steps 1–5.

Do not assume a fix from mocked tests. Radio shutdown and SD integrity need
hardware validation. If the disk is inaccessible after a cold boot, inspect
the SD backup offline instead of trying to repair or overwrite it.
