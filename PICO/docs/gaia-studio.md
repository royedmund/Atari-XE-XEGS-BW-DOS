# PICO MIDI Studio — GAIA Edition / V0.1 development checkpoint

Dedicated SH-01 instrument profile; no GM or SC-55 changes. Native 64 KiB XEGS user interface, Pico-authoritative scheduling, SD-backed projects and parameter cache. Reference: Roland SH-01 MIDI Implementation v1.01 (2010-09-01), pp. 3–8, 11–12, 20; user-supplied reference, not redistributed.

## First milestone: read-only discovery

GAIADIAG.XEX identifies the GAIA, fetches temporary patch common and all three tone blocks, and displays patch name, oscillator wave, cutoff, resonance and level. The experimental `ATARI_GAIA_STUDIO` switch defaults OFF and requires MIDIMON. No sound, patch writes, system writes or file writes are performed. The codec contains a limited validated temporary-tone DT1 encoder for future tests, not exposed over SIO in this milestone. No raw SysEx passthrough. Use existing LEKATO USB MIDI host adapter: DIN OUT of GAIA to adapter IN and adapter OUT to GAIA IN. The Pico's core 1 owns USB; core 0 posts an operation and polls its immutable completed reply. Do not run another MIDI app during discovery. A busy request blocks competing MIDI/private commands and PC maintenance; normal Atari disk service is unchanged. RQ1 replies are validated for model/device/address/length/checksum; mismatches ignored until timeout. No automatic retries or writes. Disconnect clears the discovered device ID. A failed transport requires replug/retry. Long full-patch dumps are not supported yet.

Device $6D command $6C, AUX2=0, read 76 bytes using OS SIO: AUX1 0 status, 1 identity, 2 patch common, 3–5 tones. Reply GSH! / version 1 / state (0 idle,1 queued,2 waiting,3 done,4 error) / device ID / op / data length / reserved / payload at offset 10. Full block sizes 61 (common) and 62 (tone), identity payload empty. A successful command ACK is acceptance, not operation completion. RQ1 timeout 3 s. Only one outstanding request. Old firmware lacks this command. Source-only experimental integration; no installed version number or update package assigned until SDK build succeeds.

## Host checks

    cc -std=c11 -Wall -Wextra -Werror PICO/firmware/gaia_codec.c PICO/tests/gaia_codec_test.c -o gaia_codec_test
    ./gaia_codec_test
    cc -std=c11 -Wall -Wextra -Werror PICO/firmware/gaia_codec.c PICO/firmware/gaia_session.c PICO/tests/gaia_session_test.c -o gaia_session_test
    ./gaia_session_test
    python PICO/tools/build_gaia_diag.py GAIADIAG.XEX

Host codec/session tests and XEX generation passed in development. RP2350 SDK build, Atari emulator and physical GAIA validation are pending. Add `-DATARI_GAIA_STUDIO=ON` to the existing approved full updater CMake commissioning profile with `ATARI_MIDIMON=ON`; retain the known working image, reserve an unused higher version, verify build and linker map before packaging. Do not flash an untested build. Install GAIADIAG.XEX in D2:>TOOLS. RETURN refreshes, ESC restores prior display. No PICOHD rebuild. First hardware gate: identity and repeated common/tone readback; observe user patches unchanged, test MIDI IN/OUT disconnect and prior disk/player applications.

## Design direction

GAIA is one virtual analogue part with three layered tones; do not promise separate multitimbral patches for each track. Common engine supports independent note and automation tracks, reusable patterns and 480 PPQN scheduling target. Instrument profile separates model-specific parameter IDs and bounds from generic engine. Atari renders 320-pixel ANTIC F bitmap or mixed ANTIC modes with custom fonts, partial redraw, keyboard-first controls, and no timing-critical USB work. Reuse verified SONGTUT/CHORDTUT graphics and CIO exit approach. Pico handles nonblocking scheduling, patch cache, buffered bulk transfers, and storage. Pin the existing USB and filesystem core ownership. Profile changes must be opt-in and not alter legacy playback, disk protection or firmware recovery.

Next: (1) qualify read-only communications, (2) capture original state and reversible temporary tone changes with exact readback, (3) graphical oscillator/filter/amplifier/LFO editor, (4) patch librarian with verified SD backup, temporary audition and explicit confirmed restore, (5) live edit synchronisation (TX Edit Data, no feedback loops), (6) polyphonic recording, graphical piano roll, arrangement and automation. Persistent GAIA writes disabled until user-memory backup and restoration are demonstrated. Never assume manufacturer SysEx can be replayed unvalidated. Future general MIDI and SC-55 instrument profiles separate from SH-01.

## GAIAVIEW V0.1 — native high-resolution patch inspector

A separate read-only application on the existing GSH! v1 protocol; no new firmware commands. Six rows of ANTIC 2 text, 320x96 ANTIC F bitmap (3840 bytes at $9000), six rows of text below. The bitmap does not cross a 4 KiB DMA boundary. 6502 integer line rasterizer draws independent FILTER and AMP ADSR curves from the actual selected tone values; horizontal lengths are normalized parameter values, not calibrated seconds. Vertical scale is normalized sustain. Key 1/2/3 selects a tone, RETURN refreshes identity/patch, ESC uses CIO E: reopen and clear as SONGTUT. Shows patch name, wave type, cutoff, resonance, level, LFO rate and both ADSR value sets in decimal. No patch modification or audition. Requires GAIA diagnostic firmware option and validated physical connection. Source builds with `python PICO/tools/build_gaia_view.py GAIAVIEW.XEX`. Mocked CPU checks patch data, all three tone selections, exact bitmap memory, error path and CIO exit: `python PICO/tests/test_gaia_view.py`. Hardware graphics and SysEx tests pending. The GAIA Studio workflow builds both XEX files; firmware SDK build remains separate.

## V0.2 real-hardware troubleshooting (16 December 2026)

The V0.1 text diagnostic and graphical viewer launched on the XEGS but no GAIA parameters were returned. The viewer's graph region displayed corrupted pixels. V0.2 relocates the template from $A000 (possible BASIC ROM mapping) to $7000, initializes the bitmap before DMA/communications, and displays SIO status and GAIA state separately. A mocked execution regression poisons $A000-$BFFF and verifies the exact bitmap contents. Physical rendering still needs verification.

Diagnostic status is hexadecimal in GAIADIAG and decimal in GAIAVIEW. SIO 01 means a successful OS SIO exchange; GAIA state FF (255) means no valid protocol response, 04 means the firmware reported an operation error, and 02 means the GAIA request was still pending when the client stopped polling. No physical MIDI diagnosis can be made from an SIO failure alone.

PICOUPD preflight status `01 03 03` means SIO success, package rejected, E_VERSION: the candidate is not newer or its embedded version disagrees with the header. Do not bypass the check.

The GAIA branch workflow now requests a full Pico 2 V0.6.0 trial firmware build with the established SDK 2.3.0 and pinned FatFs dependency, preserving existing disk, PC serial, terminal, tracker and MIDI features. The firmware package is only usable after a successful build and if the installed version is older. Retain the previous known-working image and SD backup; place the extracted update in the physical SD FAT `/UPDATE/ATARISIO.UPD` directory, not within a BW-DOS virtual drive. No GAIA write capability is enabled. This is an experimental branch, not the production release.
