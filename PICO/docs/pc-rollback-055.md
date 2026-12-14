# V0.5.5 — controlled physical D4 boot rollback commissioning

D4 only. Experimental rollback injection is a separately compiled option, OFF by default. **Use a disposable full SD clone with a verified full original backup, not the working SD card.** Requires independent Pico power and ability to keep Atari off during recovery verification. No physical power interruption is made while a write is in progress. No D2/D3 write expansion is enabled yet.

V0.5.4 demonstrated PCSYNC automatic cold boot, unchanged-file detection, SELECT cancellation, incomplete upload timeout and ABORT recovery on physical hardware. The prior tests did not exercise a partially applied armed journal on real SD media.

## Procedure

1. Complete all prior transactions, make and verify a full SD backup and clone, and use the clone in the Pico. Confirm normal boot. Build the test firmware once:

       powershell -ExecutionPolicy Bypass -File PICO/tools/build_pc_suite.ps1 -Minor 5 -Patch 5 -BuildDir build-pc-055 -ExperimentalHDWrite -RollbackTest -WindowsExe

2. Deploy build-pc-055/UPDATE/ATARISIO.UPD through the usual updater. Confirm FW 0.5.5, HDSTATUS safe (IDLE/APPLIED/ROLLEDBACK), and normal Atari boot. Never downgrade with a journal pending or armed. The unchanged PCSYNC V1.0 can be used. Windows File Manager V0.4.4 is unchanged; close it for this test.
3. Launch D4:PCSYNC.XEX (or existing D2 copy); leave READY, all files closed, no other SIO activity. From the repository root run:

       python PICO/tools/pc_rollback_test.py COM12 prepare D4-ROLLBACK-055.json --confirm-disposable

   Host plans a valid creation of ROLLTEST.BIN in RAM, refusing existing name. A new exclusive snapshot holds all original candidate sectors and patch hash; fsync precedes upload. The host stages the complete validated patch using the existing handoff, verifies HD PENDING and fresh PCSYNC, then sends HDROLLTEST D4 CONFIRM. Firmware waits for next resident poll, validates the pending journal, renames to HDWRITE.JRN, validates again, writes exactly one changed boot metadata record, syncs and reads it back, then retains the armed journal and locks all normal SIO. No automatic Atari boot in test mode. Host confirms both SYNC TEST_ARMED and HD TEST_ARMED and creates the matching .armed marker.
4. **Only after PASS ARM and both TEST_ARMED statuses**, power off Atari, power-cycle Pico, leave Atari off. At boot production recovery validates the mixed old/new sector images and restores all original candidate sectors, removes the armed journal and reports HD ROLLEDBACK. No actual unsynchronised/torn write is induced.
5. With Atari still off, run:

       python PICO/tools/pc_rollback_test.py COM12 verify D4-ROLLBACK-055.json --confirm-disposable

   Requires FW 0.5.5, matching snapshot and armed marker, HD ROLLEDBACK, SYNC OFF, exact old bytes of all candidate sectors, valid allocation graph, no probe file, and fresh D4 staged-write capability.
6. Boot Atari, confirm D1–D4 directories, then verify a normal new-file PCSYNC installation on disposable D4.

The test is not a full image hash or proof against arbitrary power loss, torn writes, FAT corruption or SD controller failure. A failed or ambiguous test requires inspection and preservation of the clone, backup, snapshot and journal; never blindly retry, reset or manually delete journals. If power fails before the test arms, a pending patch can be applied normally by boot recovery (on the clone only). If recovery faults, normal SIO remains blocked. Firmware acceptance now distinguishes a journal fault from a firmware boot failure so the try-before-buy boot path can retain the recovery-aware firmware instead of exposing an old implementation; this change is not itself physically validated.

## Next gate: D2/D3

After successful physical rollback and normal post-recovery installation, extend the transaction format to explicitly bind the destination unit and its identity; preserve legacy D4 recovery and reject D1/D8. Parameterise all read/write paths and add wrong-unit, stale, protection and cross-partition isolation tests. D2 and D3 remain read-only from Windows in this build. Do not treat the opt-in test firmware as a production release.

## Physical commissioning result — 14 December 2026 (AEDT)

Operator reported HD TEST_ARMED on an initial verification attempt before Pico restart; the utility refused to verify. After a complete Pico power cycle, HDSTATUS reported HD ROLLEDBACK. Independent host verification on COM12 then reported:

```text
PASS BOOT ROLLBACK: 8 candidate sectors restored byte-for-byte.
PASS: probe absent; allocation graph valid; fresh staging capability available.
Keep snapshot and backup; now boot Atari and check normal DOS access.
```

**PASS:** controlled armed-journal recovery on physical hardware, all eight candidate sectors restored, probe absent, allocation graph valid, staging available. Retain snapshot, marker and backup. This is not a test of arbitrary torn writes or a whole-volume hash. Normal Atari boot/D1–D4 access and a successful new-file PCSYNC installation with post-boot byte verification on the test clone remain to be confirmed. D2/D3 remain read-only from Windows. [CI run 49240134759](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/runs/49240134759) passed for V0.5.5 source commit 6ca9cad. No firmware changes or photographs added.
