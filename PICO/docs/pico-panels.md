# PICO dashboard style

Use JUKEBOX as the reference for new 40-column dashboards. Keep the inverse title and version on top, group related data between continuous rules and put the keyboard controls at the foot. Give the active task the largest area. Use a meter only for a measured quantity. For an unknown total show activity and a count.

Use tools/pico_panel.py to group logical rows in display order. Reserve columns 0 and 39 for borders. Update the interior of live rows only. The builder distributes spacing across 192 scanlines. It shares the JUKEBOX font artwork and needs no display list interrupts. Reserve $8400 for the display list, $8600 for rule artwork and $8800 through $8BFF for the font. Run python PICO/tests/test_pico_panel.py with py65 installed.

## Coverage

- MIDI and diagnostics — MIDIDEV, MIDIMON, PIANO THRU, AXIOM, AXREC, AXSTUDIO, GAIADIAG and GAIADUMP. MIDIMON and PIANO show strike velocity on note-on events.
- Networking — PCSYNC, WIFISYNC, WIFI, IPCONFIG, PING, NETTIME and FTP.
- Hardware — PICOBUS and PICOUPD use outlined progress bars.
- DOS transfers — IMPORT2, IMPNEW, EXPORT2 and XFERSYNC keep the scrolling console. They use an inverse heading, matching colours and block indicators where applicable.

Keep the entire viewport available to Telnet, tutors, graphical editors and dense displays. Leave small command-line utilities compact.
