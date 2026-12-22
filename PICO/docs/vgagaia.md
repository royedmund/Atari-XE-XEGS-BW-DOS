# VGAGAIA.COM on Pico 2 W VGA8 0.7.42

This test player uses the VGAMULTI browser, folder and random playlist, VGA
route table and Atari 16-channel source meters. It plays GAIA PCM sounds.
The front-panel synth patch stays outside the arrangement. The existing
VGAMULTI.COM keeps its normal SC-55 routing.

## Before pressing RETURN

Use the **VGA8** build. Standard firmware and the previous 0.7.41 VGA build
do not implement launch 93. Keep your working firmware and disk image.
Use a spare card or copy VGAGAIA.COM to D2:>MUSIC. The listing under
SD /MIDI is separate from the BW-DOS application directory.

All devices on one DIN cable hear the same bytes. Use a MIDI THRU box or
true THRU connections. Feed the SC-55, EMT-10 and RD-6 unfiltered. Put a
channel filter immediately before GAIA IN. **Block channel messages on 1
and 16 only on the GAIA branch. Pass SysEx, channel 10 and all other
channels.** A plain THRU lead does not isolate those parts. Without a filter
you may hear doubled piano or pitched drum notes. Do not connect a MIDI
return loop. Start with the volumes low.

| Device | Set on the device | Output from the player |
|---|---|---|
| Yamaha EMT-10 | Channel 1, Omni off, program reception on | One selected voice on channel 1 |
| Behringer RD-6 | Receive 16, pattern stopped | Drum triggers on 16 |
| Roland GAIA SH-01 | Synth RX/TX 1, Remote Keyboard off, enable GM2 reception | PCM on 2–9 and 11–15, percussion on 10 |
| Roland SC-55 | Device ID 17 (10 hex), Rx SysEx on | Receive channel OFF for every part |

Close WIFISYNC, stop playback, run VGAGAIA and confirm these settings.
ESC before RETURN cancels without contacting the rig. Wait for the VGA
status ending in SENT. This indicates USB transmission only. Check the
SC-55 part settings and listen to each module separately. Stop if the
SC-55 sounds or the GAIA doubles an instrument.

Copy GAIARIG.MID into the SD MIDI folder. Press P or RETURN to play.
Expect two GAIA string notes, four Yamaha piano notes, then kick, snare,
closed and open hats, low and high toms, clap and cymbal on RD-6, followed
by cowbell and low conga on GAIA. The RD-6 hardware voice selector can
affect clap/cymbal playback. SPACE stops and ESC exits. D toggles both
drum destinations while stopped. The - and = keys move up and down.
R changes random playback, F opens the browser and U moves up a folder.

## Which player gets a part?

The Pico scans the first sounding program on each source before playback.
A source without a program starts at GM 0. All 12 mode (key 2, default)
prefers GM 0/1, then 4/5, then other direct matches. Lowest source number
wins equal priority. Key 1 restricts Yamaha eligibility to these pianos.
Only one source owns the EMT-10 for the song. Other voices use GAIA.
C/B select a source and E cycles Auto, GAIA, EMT preference and mute
while stopped. T resets policies. An unsupported preference cannot force
an invalid Yamaha voice. An active chord keeps its old patch until its
notes and pedals release. A later unsupported program uses GAIA.
There are 13 independent GAIA melodic destinations. If the initial
assignment exceeds that, mute a source before retrying. A later allocation
failure also stops playback. The player never shares two independent parts
on the same output channel.

| GM program (zero based) | EMT-10 program | Sound |
|---|---|---|
| 0, 1 | 0, 1 | Piano 1, 2 |
| 4, 5 | 2, 3 | Electric piano 1, 2 |
| 6 | 4 | Harpsichord |
| 24 or 25 | 5 | Guitar |
| 48 or 49 | 6 | Strings |
| 61 | 7 | Brass |
| 52 or 53 | 8 | Choir |
| 32 | 9 | Upright bass |
| 33 or 34 | 10 | Electric bass |
| 36 or 37 | 11 | Slap bass |

Source 10 splits by note. RD-6 gets 36, 40, 42, 45, 46, 50, 39 and 51.
Kick 35 maps to 36 and snare 38 maps to 40. Other notes retain their GM
numbers on GAIA 10. Note offs follow the same route, including velocity-zero
note ons. The drum row shows the latest destination.

## Startup messages and recovery

After releasing sustain and sending All Sound Off on each channel, the
USB worker sends these 23 SysEx messages. Hexadecimal values follow.

1. GM2 System On `F0 7E 7F 09 03 F7` is a broadcast. Wait 100 ms.
2. Send 16 SC-55 temporary DT1 writes `F0 41 10 42 12 40 bb 02 10 cc F7`
   for bb from 10 through 1F. Block 10 controls part 10. The checksum cc
   makes the sum of the three address bytes, data and checksum zero modulo
   128. The first checksum is 1E and the last is 0F. Wait 40 ms per write.
3. EMT-10 messages `F0 43 73 11 11 nn F7` use 08, 18, 41, 50, 60 and 70
   in that order with 40 ms spacing. These select neutral tone and attack,
   eight-note mode, standard touch, normal bass and all notes. The Yamaha
   voice is a Program Change. RD-6 channel selection is manual.

Song SysEx is suppressed. No patch dump, flash write or GS reset is sent.
Settings may survive exit. Note your settings before starting. To return
to the usual SC-55 assignments, stop the player and send SC55ON.SYX to the
SC-55 with a SysEx utility set to 40 ms or more between messages. This
restores standard receive channels, not a backup of custom assignments.
Return RD-6 to channel 10 before using the original VGAMULTI setup. Restore
your previous Yamaha panel and GAIA mode as needed.

## Atari and Pico exchange

The Atari confirms locally, reads VU16, then issues SDK 92 (`vga_gaia`).
Native generators can call `bus.bind(a,0x7100,40,'vga_gaia')` then JSR
pico_vga_gaia. BASIC clients can use ID 92 in PICOBUS after obtaining
confirmation themselves. The SDK itself has no interactive prompt.
The existing metadata read uses command $4D with AUX1 93 and AUX2 250,
DCB timeout 2, reply 40 bytes. Bytes 0–3 are META, 4 is 250, 5 is 93,
and 6–39 are zero. A busy player or unavailable VGA can reject the open.
An old firmware error or bad echo stops launch. Never fall back to 91.

Success queues PENDING, then the USB core advances to SENDING and SENT
or FAILED. With USB attached allow about 1.1 seconds. VU16 polling (ID 84)
reports USB wait during setup or error on failure at offset 7. The Atari
uses the VGAMULTI play values 84/85 (piano), 86/87 (all), odd for muted
drums. The Pico gates playback on SENT. After a USB reconnect, an open
session requeues setup. Stop and close with IDs 38 and 82. Close cancels
remaining setup at message boundaries. A lost reply may mean partial setup.
Close the session before retrying, check cabling and run the complete setup
again. After a Pico reset relaunch the app.

## References

- [Roland SH-01 MIDI implementation](https://static.roland.com/assets/media/pdf/SH-01_MI.pdf), GM2 System On
- [Yamaha EMT-10 manual](https://data.yamaha.com/files/download/other_assets/2/320652/EMT10E.PDF), MIDI implementation
- [Roland SC-55 part receive settings](https://www.sweetwater.com/sweetcare/articles/roland-sc-55-part-rx-off-system-exclusive-messages/)
- [RD-6 project note map](../devices/RD6.json)
