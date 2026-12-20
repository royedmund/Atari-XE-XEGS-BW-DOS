# VGAMULTI 0.7.34 · RD-6 and Roland split percussion

Back up the SD card and install ATARISIO.UPD via PICOUPD. Keep VGAMULTI.COM from 0.7.33. The playlist and Yamaha controls are unchanged. Use the existing shared DIN chain, with RD-6 receiving on channel 10, EMT-10 on channel 1 and SC-55 Device ID 17 with Rx SysEx on. Start with the standard SC-55 part mapping and rhythm kit.

During validation the Pico selects one sounding GM drum key for the whole song. The first exact RD-6 note wins. If none occurs, the first related note wins. Repeated hits and note-offs follow the same route. Silence and velocity-zero releases do not claim a voice. Other percussion, including related keys, retains its original note number on the Roland. With no match the entire drum part goes to the Roland. D mutes both drum outputs.

| RD-6 voice | Direct key | Related GM keys |
|---|---|---|
| Kick | 36 | 35 |
| Snare | 40 | 37, 38 |
| Low tom | 45 | 41, 43 |
| High tom | 50 | 47, 48 |
| Clap | 39 | |
| Cymbal | 51 | 49, 52, 53, 55, 57, 59 |
| Open hat | 46 | |
| Closed hat | 42 | 44 |

For songs needing Roland percussion, VGAMULTI temporarily turns off Roland melodic part 16 and moves rhythm part 10 to receive channel 16. Channels 2–9 and 11–15 remain available for 13 Roland melodic parts. Exhausting these channels stops playback. After Stop or completion the player sends the standard VGAMULTI settings again, rhythm part off and part 16 back on 16. These are one-way GS messages. After a cable or power interruption verify those settings before continuing. To return to normal GM use, restore parts 1, 10 and 16 to their own channels. Source drum kit changes are not forwarded.

Copy DRUMS.MID to /MIDI and play with Random off. The first four beats should come only from the RD-6. The next twelve should come only from the SC-55. The VGA row for SRC 10 should show Kick. Check the outputs separately. Physical confirmation is pending.

References
- [RD-6 Quick Start Guide, MIDI note table](https://mediadl.musictribe.com/media/PLM/data/docs/RD-6/RD-6_QSG_WW.pdf)
- [Roland SC-55 Owner's Manual, MIDI implementation](https://cdn.roland.com/assets/media/pdf/SC-55_OM.pdf)
