# Windows Wi-Fi File Manager 1.2

Use [Pico 2 W firmware](wifi.md) and a trusted private LAN. The connection has no encryption or client password. Never forward TCP 2350. Keep a verified offline backup before changing an image.

1. Close Atari files. Run `D2:>COMMS>WIFISYNC` or run `PCSYNC` and press **W**. Wait for READY.
2. Enter the displayed IPv4 address in PicoSIO-WiFi.exe and click **Connect**.
3. Choose a destination. Double-click folders to open them. Select local files and choose **Upload** or select remote files and choose **Download**.
4. Leave both devices powered during installation. A changed D2, D3 or D4 image triggers an Atari cold start. Reopen sharing, reconnect and use **Verify installed** with the original files. Press SELECT when idle to close sharing.

| Destination | Behaviour |
| --- | --- |
| D1, D8 | Browse, download or back up only |
| D2, D3, D4 | Browse, download, back up or stage files in existing directories. Identical files skip installation. |
| SD TRANSFER | Exchange files with IMPORT2 and EXPORT2 |
| SD MIDI | Transfer MIDI songs |
| SD UPDATE | [Stage a newer firmware package](pcsync-update.md) for local confirmation |

If the connection drops during installation, check the Atari and the drive status before retrying. Never interrupt an active write. Use the offline PICOHD File Manager on a backup for folder creation, rename and deletion.
