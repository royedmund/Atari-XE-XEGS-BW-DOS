# PCSYNC.XEX V1.0 — firmware V0.5.4, File Manager V0.4.4 candidate

Experimental, D4 only. PCSYNC must be loaded before staging, with all files closed. No physical hardware reset line is used. The Pico applies the existing checked journal while the Atari remains in RAM; PCSYNC invokes the Atari OS cold-start vector only after successful installation. The Pico itself does not reboot in this path. This is an experimental commissioning candidate; partial real-hardware validation is recorded below. Automatic installation and Atari cold start have now been confirmed by the operator on real hardware.

1. Keep verified backups; use disposable D4. Complete any pending V0.5.3 transaction before upgrading. Build with -ExperimentalHDWrite.
2. Transfer PCSYNC.XEX by the legacy SD TRANSFER / IMPORT2 route, while the Atari is idle. Install to a known existing directory (e.g. D4 root). Launch PCSYNC from BW-DOS after closing all files and stopping MIDI.
3. The Atari displays READY. Normal SIO is locked; only PCSYNC's private SIO status command is serviced. Press SELECT to cancel before a transfer or pending install; no disk changes will be made. Do not reset the Atari or Pico during a transaction.
4. In Windows select D4 and an existing directory. Leave Auto cold boot (PCSYNC) checked and confirm the backup. Identical file overwrites do not need a filesystem change. After staging, the host requests HDINSTALL only if the resident handshake is fresh. The Pico waits for the next resident poll before installing. It uses the existing journal validation and recovery path. On success PCSYNC acknowledges release and jumps to COLDSV $E477; no DOS access is performed by PCSYNC after release.
5. Windows reports successful installation and cold-start acknowledgement, NOT proof that the OS booted. Wait for Atari boot to finish before refreshing or verifying installed bytes.

Without PCSYNC, or with automatic cold boot unchecked, the V0.5.3 manual joint cold restart procedure still applies. Ordinary FAT32 uploads and reads do not trigger a reboot; no-change native uploads leave PCSYNC waiting (SELECT to exit). PCSYNC is a foreground maintenance utility, not a background DOS driver. D1–D3/D8 remain read-only from Windows.

An expired or lost PCSYNC connection does not silently release the disk gate. A reset while waiting may require a deliberate joint cold power cycle. If installation is in progress do not interrupt power. SYNC RECOVERY, HD RECOVERY or ambiguous communication requires status inspection and preservation of the journal/backup; never blindly retry or downgrade. If installed but release not acknowledged, keep Atari off the disks until a safe restart can be arranged. Real SD power-loss behavior is not proven by tests.

CLI diagnostics (File Manager closed): python PICO/tools/pc_sync.py COM12 status
Build from repo root: powershell -ExecutionPolicy Bypass -File PICO/tools/build_pc_suite.ps1 -Minor 5 -Patch 4 -BuildDir build-pc-054 -ExperimentalHDWrite -WindowsExe
Output: build-pc-054/ATARI/PCSYNC.XEX, build-pc-054/UPDATE/ATARISIO.UPD, build-pc-054/WINDOWS/PicoSIOFileManager.exe.

## Real-hardware commissioning — 14 December 2026 (AEDT)

Atari XEGS / Pico 2 and Windows 11, COM12. Operator evidence confirms:

- PCSYNC.XEX V1.0 launched from D2: and displayed READY, establishing the initial maintenance handshake.
- File Manager V0.4.4 ran with Auto cold boot (PCSYNC) enabled and browsed native D4.
- An identical-file upload displayed No changes required and No filesystem changes — no reboot required. No transaction was needed.
- Verify installed reported one installed file matching its Windows original byte-for-byte; the displayed D4 selection was REBOOT.XEX (15 bytes).
- D4 directory also displayed AXREC.XEX (5837 bytes), PCTEST.XEX (294 bytes), PROJECTS, TEMP and TRANSFER.
- GitHub [CI run 49229114766](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/runs/49229114766) passed for commit 341679a, including host tests, Atari client generation, firmware and Windows builds.

Subsequent changed-file test: Windows File Manager V0.4.4 displayed Installation completed successfully, confirming one selected file was processed, journal installation succeeded and the Atari cold-start request was acknowledged. The operator separately confirmed that the Atari rebooted. This establishes a successful automatic installation and cold boot on real hardware. Byte-for-byte verification of this newly installed file after reboot is still outstanding. SELECT cancellation, failure recovery, physical interruption tests, and expansion to D2/D3 remain outstanding. Existing manual joint cold-power-cycle fallback remains in effect without a successful PCSYNC handshake. The earlier photographs remain excluded at the operator's request. The later Windows installation-success screenshot (image(20261214-071102).webp) is explicitly approved for the milestone gallery.


## Controlled pre-install interruption test (host-only)

Operator reported SYNC OFF and HD APPLIED after the cancellation checkpoint. No pending transaction or fault was reported. Normal DOS directory access and SELECT return are not independently evidenced by these two status lines.

Use a verified backup and disposable D4. Close File Manager and other serial clients. Launch D2:PCSYNC.XEX, leave READY displayed, do not access Atari disks. Run from repository root:

    python PICO/tools/pc_recovery_test.py COM12 --confirm-backup

The utility requires firmware exactly 0.5.4, fresh PCSYNC READY, D4 staged-write capability and safe HDSTATUS. It plans a valid creation of RCVTEST.BIN in RAM (rejects existing names), transfers only 128 bytes of the pending patch, and deliberately never sends END or HDINSTALL. First allow the firmware inactivity timeout to discard staging, then repeat using explicit ABORT. A third partial attempt checks that the prior ABORT cleaned up its temporary file. Each trial verifies original bytes of all candidate changed sectors, absence of the probe and the allocation graph. It does not hash every sector of the partition, verify physical SD power-loss durability or exercise armed journal rollback. An error stops the test; inspect status before recovery.

After success press SELECT on Atari, check SYNC OFF and unchanged safe HDSTATUS, and confirm DIR on D1–D4. Then perform an ordinary new-file upload on the backed-up D4 and verify it after reboot. Do not intentionally cut power during journal application. Physical rollback testing remains a separate controlled milestone.

## Physical pre-install recovery results — 14 December 2026 (AEDT)

Operator confirmed SELECT cancellation with the Atari returning to the BW-DOS D1: prompt and previously reported SYNC OFF / HD APPLIED. The live recovery utility subsequently reported:

```text
Initial status: HD APPLIED / SYNC READY
timeout: partial stage accepted (128/4340 bytes); no END sent.
PASS TIMEOUT: 8 candidate sectors unchanged; allocation graph valid; probe absent.
abort: partial stage accepted (128/4340 bytes); no END sent.
PASS ABORT: 8 candidate sectors unchanged; allocation graph valid; probe absent.
abort: partial stage accepted (128/4340 bytes); no END sent.
PASS ABORT: 8 candidate sectors unchanged; allocation graph valid; probe absent.
PASS: timeout and explicit ABORT permit new staging sessions; D4 candidate sectors unchanged.
```

Result: PASS for physical incomplete-stage timeout, explicit ABORT, repeat staging, candidate-sector preservation and allocation validation. This does not establish whole-partition byte equality or physical armed-journal rollback. Final SELECT cancellation and normal DOS access after this particular test run, followed by an ordinary changed-file install and post-boot verification, remain to be confirmed. Do not interrupt power during installation on the working SD card. Plan armed-journal rollback separately on disposable media. D2/D3 write access remains disabled. No new photographs included.

Next commissioning candidate: [V0.5.5 controlled physical boot rollback](pc-rollback-055.md). No D2/D3 writes enabled yet.
