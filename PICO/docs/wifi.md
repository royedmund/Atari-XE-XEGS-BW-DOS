# Pico 2 W · Wi-Fi 0.7.2

Experimental Windows x64 and Atari XL/XE/XEGS build. Use a spare Pico 2 W and a copy of your SD card for commissioning. Keep your working Pico 2 and its firmware intact.

## Automatic connection

With a valid WIFI.CFG at the SD root, AUTOCONNECT=YES (the default) starts the radio during Pico boot. The Pico polls the link while SIO is idle and retries dropped connections. Power cycle after editing WIFI.CFG. Set AUTOCONNECT=NO for manual use and press R in WIFI to join.

Exiting an app or missing its three-second heartbeat closes its services. With automatic connection enabled, the radio stays associated. File sharing, FTP, Telnet, ping and NTP require their respective foreground commands. PCSYNC still controls remote firmware staging. The RS-232 MAX3232 interface remains supported.

## First installation on a new board

1. Use a **new, blank Pico 2 W**. Disconnect the Atari, SD hardware and MIDI adapter. Connect the board to the PC by USB while holding BOOTSEL. Copy only PARTITION.UF2 to the BOOTSEL drive first. This changes the flash layout. Never apply it to the working Pico 2.
2. Disconnect, hold BOOTSEL and reconnect the Pico 2 W. Copy PICO2W.UF2. Disconnect USB before installing the board in the powered-off interface. Do not connect two power sources together.
3. Put WIFI.CFG at the physical FAT32 SD card root alongside PICOHD.IMG. Edit SSID and PASSWORD in a plain-text editor. Use a 2.4 GHz WPA2 personal network with DHCP. The Australian radio setting is compiled in. Keep the file private, under 1,025 bytes, without a UTF-8 BOM. The password can contain spaces and equals signs.
4. In the offline PICOHD File Manager, open a copy of your image. Select D2 then COMMS. Import the .COM files from the COMMS folder, save and safely eject the card. If the kit includes a prepared image, use it only when you want the v003 baseline instead of changes on your live card.
5. Power up. Confirm normal BW-DOS boot. Run D2:>COMMS>WIFI. Check the assigned IP. Press ESC. Run IPCONFIG to check the connection again. The LED indicates radio initialisation. It is not a disk-mount indicator on this board.

## Commands in D2:>COMMS

| Command | Operation | Exit |
| --- | --- | --- |
| PCSYNC | Wait for READY, then press W for wireless firmware staging. | SELECT after staging |
| WIFI | Show DHCP address. R retries the connection. F toggles Windows file access when configured. | ESC or SELECT |
| IPCONFIG | Show Wi-Fi status, DHCP IPv4 address and gateway. R retries the connection. | ESC or SELECT |
| PING | Wait for an IP. Type an IPv4 address or hostname and press RETURN for one echo. A blank entry tests the local gateway. ESC clears the target. | SELECT |
| TELNET (also WIFITERM) | Type a hostname or IPv4 address with optional port, then RETURN. An empty entry uses HOST and PORT from WIFI.CFG. ESC clears the entry before connection. | SELECT |
| NETTIME | Request NTP time and show the Pico clock. S requests another sync. Australia/Sydney uses the current NSW daylight-saving rule. UTC is also supported. | ESC or SELECT |
| FTP | Press G after connection to fetch the configured FTP_PATH into the physical SD TRANSFER folder. | ESC or SELECT |

TELNET and its WIFITERM alias start in lowercase and reset Caps Lock to lowercase on every successful connection, including reconnects. Hold Shift for capitals or use Caps to switch case during the session. The terminal restores the previous BW-DOS shift lock on exit. Server output retains its original case. Client 0.7.4 works with Pico 2 W firmware 0.7.2.

TELNET is a 40-column, 24-row monochrome terminal with Telnet window negotiation, cursor movement, erase and inverse video. It is a subset of ANSI, with no 80-column emulation. NETTIME keeps the clock in Pico RAM until reset. It does not set the BW-DOS clock. NETTIME and TIMESYNC can request NTP time.

PING requires firmware 0.7.2 or later. Press RETURN again to repeat. A reply shows the responding IPv4 address and elapsed milliseconds. DNS has an eight-second deadline and echo has a three-second deadline. A timeout may mean the target filters ICMP. TELNET and PING accept up to 39 characters inside the application. These commands do not parse BW-DOS command-line arguments.

FTP supports one passive EPSV binary download at a time on port 21. Set FTP_HOST, FTP_USER, FTP_PASSWORD and FTP_PATH. Use an uppercase Atari 8.3 basename, for example /pub/DEMO.MID. Create TRANSFER on the SD card first. Existing files are never replaced. A failed transfer may leave WFTP.TMP after power loss. Check that file offline before removing it. No directory browser or FTP upload.

## Wireless Windows File Manager

1. Extract the kit and run the unsigned PicoSIO-WiFi.exe on Windows x64. Choose **Generate and copy key**. Paste the 64 characters into FILE_KEY in the SD copy of WIFI.CFG and set FILE_MANAGER=YES. Store the same key privately for your next Windows session. Do not use the Wi-Fi password as this key.
2. Restart the Pico with the updated card, then run WIFI. Wait for the IP address, then press F. Leave WIFI open during the operation. PCSYNC can also enable file access with W.
3. Enter the displayed IPv4 address in **COM or Pico IP**, paste the matching key into the masked field, and choose **Connect / Refresh**. Use SD TRANSFER for a small upload and download first. Compare the resulting bytes. COM port operation is still available.
4. D1 remains read-only. D2–D4 changes use the existing experimental staging mechanism. Confirm the backup first. After a staged drive write follow the cold-restart prompt for both devices, then verify the installed files. Automatic PCSYNC reboot applies to serial only.
5. Press F again or exit WIFI to close access. If the connection fails, check the session before retrying a write.

Use a trusted private LAN. TCP 2350 uses per-session random challenges, sequence numbers and HMAC-SHA256 authentication. File contents are not encrypted. Telnet and FTP are also plaintext. Do not expose the service to the internet or commit credentials. The sample has file access and wireless updates disabled.

## Later firmware updates

A fresh board requires the two BOOTSEL files above. Never try to install an equal version. For a strictly newer **Pico 2 W** trial package, enable FILE_MANAGER and WIRELESS_UPDATE in WIFI.CFG, run [PCSYNC 1.1](pcsync-update.md), wait for READY and press W. WIFI with F alone cannot authorise firmware uploads. Use **SD UPDATE** in the Windows manager to upload ATARISIO.UPD. This stages the package only. Press SELECT to exit PCSYNC and run D2:>TOOLS>PICOUPD to review and confirm installation. Restore WIRELESS_UPDATE=NO afterwards.

The updater checks the W-specific marker, version, SHA-256 and slot layout, streams sectors from SD to the inactive slot, verifies readback, and publishes the first sector last. The trial must boot and be accepted. These checks are not a publisher signature. Use only builds you trust. Physical rollback and power-interruption tests are still required.

## Build and validation

The wifi.yml and wifi-client.yml workflows build the RP2350 firmware and Windows program. The factory and trial builds use different boot flags. The W firmware uses the existing 64 KiB offset and two 1 MiB application slots. The wireless firmware is included in each application.

For local client builds create an output directory and run `python PICO/tools/build_wifi.py output`. Run `python PICO/tests/test_wifi.py` with py65 installed. On a host with a C compiler run `python PICO/tests/test_wifi_session.py` for the simulated radio lifecycle. The console C test exercises Telnet negotiation and row boundaries. These checks do not establish physical SIO timing, RF behaviour or flash recovery.

## BW-DOS clock

Copy TIMESYNC.COM into D2:>TOOLS. At the BW-DOS 1.5 prompt, load the software clock once per boot if no clock driver is already installed. Then run the sync command.

```text
D1:>DOS>CLOCK.SYS ON
D2:>TOOLS>TIMESYNC
```

The utility requests network time, sets the date and time through BW_SETTD and verifies them through BW_GETTD. It reports DD.MM.YY and 24-hour HH:MM:SS and returns to DOS. Run TIMESYNC again to correct software clock drift. No startup changes are required. CLOCK.SYS uses the Atari timer and can lose time during heavy SIO. NETTIME remains a display utility.

Keep a single [TIME] section in the SD root WIFI.CFG. The existing Sydney setting works with firmware 0.7.2 and automatically follows NSW daylight saving.

```ini
[TIME]
NTP_SERVER=au.pool.ntp.org
TIMEZONE=Australia/Sydney
```

For fixed standard time on firmware 0.7.3 or later, add `OFFSET=+10` under [TIME]. It overrides TIMEZONE in either order. Use a whole hour from -12 to +14. Invalid or duplicate offsets prevent the configuration loading. Remove or comment out OFFSET to resume the timezone rule. Power cycle the Pico after editing the file. Never commit private credentials.

Firmware 0.7.2 ignores OFFSET and may return its running clock before the fresh NTP response arrives. Firmware 0.7.3 waits for a new reply to the explicit sync request. A timeout leaves the BW-DOS clock untouched. Check Wi-Fi and outbound UDP port 123 if this happens.
