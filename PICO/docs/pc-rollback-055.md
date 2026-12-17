# V0.5.5 — controlled physical D4 boot rollback commissioning

> Historical engineering notes. Use the [Wi-Fi guide](wifi.md) for the current release.

D4 only. Experimental rollback injection is a separately compiled option, OFF by default. **Use a disposable full SD clone with a verified full original backup, not the working SD card.** Requires independent Pico power and ability to keep Atari off during recovery verification. No physical power interruption is made while a write is in progress. No D2/D3 write expansion is enabled yet.

V0.5.4 demonstrated PCSYNC automatic cold boot, unchanged-file detection, SELECT cancellation, incomplete upload timeout and ABORT recovery on physical hardware. The prior tests did not exercise a partially applied armed journal on real SD media.

## Historical test

On a disposable D4 clone, the operator staged ROLLTEST.BIN, armed the test journal and restarted the Pico. The host checked the saved snapshot, directory and allocation graph. Production firmware disables fault injection. This test covered the candidate sectors only.

## Physical commissioning result — 14 December 2026 (AEDT)

The tool refused verification while the drive reported HD TEST_ARMED. After a complete Pico power cycle, HDSTATUS reported HD ROLLEDBACK. The host recorded the following result.

```text
PASS BOOT ROLLBACK: 8 candidate sectors restored byte-for-byte.
PASS: probe absent; allocation graph valid; fresh staging capability available.
Keep snapshot and backup; now boot Atari and check normal DOS access.
```

**PASS:** controlled armed-journal recovery on physical hardware, all eight candidate sectors restored, probe absent, allocation graph valid, staging available. Retain snapshot, marker and backup. This is not a test of arbitrary torn writes or a whole-volume hash. Normal Atari boot/D1–D4 access and a successful new-file PCSYNC installation with post-boot byte verification on the test clone remain to be confirmed. D2/D3 remain read-only from Windows. [CI run 49240134759](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/runs/49240134759) passed for V0.5.5 source commit 6ca9cad. No firmware changes or photographs added.
