# BW-DOS 1.5 — PICO MIDI Edition: Windows file transfers and cold boot

> V0.5.3 / File Manager V0.4.3 baseline. See [PCSYNC V0.5.4 experimental candidate](pcsync-054.md) for optional coordinated installation and Atari OS cold start. The manual cold-boot fallback remains mandatory without a successful PCSYNC handshake.

Current experimental baseline, 14 December 2026: Pico firmware V0.5.3, PicoSIO File Manager V0.4.3, serial Protocol 2. Original BW-DOS 1.5 and its attribution remain unchanged. These are Pico integration extensions, not original BW-DOS features.

**IMPORTANT: A Windows upload that changes the native BW-DOS filesystem requires a cold restart of BOTH the Pico and Atari before the new file can be used.** The Windows transfer completion message alone is not evidence that the file is installed. There is no automatic restart in this version.

## Which operations require a cold boot?

| Operation | Cold boot required? |
| --- | --- |
| Browse D1–D4 or D8, download files, verify installed files, back up a partition | No |
| Ordinary upload or overwrite in native FAT32 /TRANSFER | No |
| Upload or overwrite a MIDI file in FAT32 /MIDI via existing CLI | No; refresh the MIDI browser and reselect |
| Stage ATARISIO.UPD in FAT32 /UPDATE | No for upload alone; firmware installation has its own updater and reboot procedure |
| Upload or replace a file in a native BW-DOS partition using Windows File Manager | Yes, after a transaction is successfully staged; D2–D4 with V0.5.7 candidate; D4 only with earlier firmware |
| IMPORT2/EXPORT2/XFERSYNC under BW-DOS using normal DOS file operations | No additional Windows maintenance reboot for these operations |

## Supported access and limitations

| Destination | Current Windows support |
| --- | --- |
| D1 SYSTEM | Read-only; no system maintenance write mode yet |
| D2 DEV | Experimental staged native writes in V0.5.7 candidate |
| D3 MUSIC | Experimental staged native writes in V0.5.7 candidate |
| D4 WORK | Experimental file creation/overwrite in existing directories, only with write-enabled firmware and a verified backup |
| D8 removable | Read-only |
| SD TRANSFER | Bidirectional legacy exchange |

Native writes require a supported BW-DOS $20 filesystem with 256-byte data sectors inside PICOHD.IMG. A transaction may contain at most 512 changed sectors, including metadata and old/new sector records; this is not a 512-file limit. Split large batches. No native directory creation, rename, delete, format or arbitrary image replacement through the Windows tool. Protected files/directories and boot-file replacement are refused. New files require free space; replacement allocates new sectors before releasing the old allocation. A failed validation must not be bypassed.

Use a trusted local RS-232 connection (no authentication), currently COM12 in the commissioning setup, 115200 8N1, no flow control. Keep the Atari idle, save work and close files, stop MIDI playback and avoid other SIO activity throughout a PC maintenance operation. The Pico deliberately suppresses normal SIO traffic while a maintenance session is active; an Atari request may time out and appear frozen.

## Native D4 write procedure — mandatory restart

1. Back up D4 and validate the backup with the offline checker and BW-DOS CHKDSK/Altirra. First commissioning must use a disposable backed-up partition. Keep the original full SD backup as well.
2. In File Manager select D4 and the existing destination directory. Select or drag local files and explicitly confirm any overwrite. Do not use the Atari during the operation.
3. Windows validates the filesystem allocation graph and prepares a transaction containing old/new sector images and new file data. The exclusive read session hands off directly to the upload session. The Pico receives the data in FAT32 /TEMP/HDPART.TMP, verifies the stored data and preflights old sector contents before renaming it to /TEMP/HDWRITE.PND.
4. The message **Staging completed successfully** means the transaction has been accepted, NOT that files are installed. The Pico keeps SIO locked. Do not run DOS commands, IMPORT2, REBOOT.XEX, or attempt another upload in this state.
5. Cold power-cycle **both** Atari and Pico. If independently powered, switch off the Atari, restart the Pico and let its recovery/transaction processing complete before switching the Atari back on. If jointly powered, perform a complete joint power cycle; do not use the Atari until the Pico has completed startup and disks respond. Do not interrupt the Pico during application of the transaction. Before serving normal disk requests, the Pico arms /TEMP/HDWRITE.JRN, applies the checked sector changes, synchronises and reads back each sector, and removes the journal on success.
6. Refresh the Windows remote directory. Query HDSTATUS if necessary. Select the local original(s), navigate to the matching destination, and click **Verify installed** to compare bytes. Only after installation and verification should the new Atari file be treated as ready to use.

REBOOT.XEX jumps to the Atari OS cold-start vector $E477. It does not reset the Pico and is not a substitute for a physical joint cold restart. It may be impossible to load during the SIO lock. The Atari RESET key alone is also insufficient. Automatic coordination (proposed PCSYNC.XEX) is not implemented.

## Completion messages and status

File Manager V0.4.3 shows completion dialogues for ordinary uploads, downloads, backups and verification; ordinary transfer progress clears after acknowledgement. Native D4 staging has its own restart-required message. A full progress bar describes transfer progress, not installation.

Close the File Manager before using the CLI on the same COM port:

```powershell
python PICO/tools/pc_hd_write.py COM12 status
```

| Status | Meaning / action |
| --- | --- |
| HD IDLE | No reported pending transaction or apply/rollback result in this boot |
| HD PENDING | Transaction staged; cold restart both devices as above |
| HD APPLIED | Firmware reports application at startup; verify actual installed file(s) |
| HD ROLLEDBACK | Interrupted transaction was rolled back; verify originals and filesystem before trying again |
| HD RECOVERY | Stop using the disks; do not flash, downgrade, delete/rename journals, or blindly retry; preserve media and backup for recovery |

HD APPLIED and HD ROLLEDBACK describe the current boot, not every subsequent transfer. They are not persistent file verification records. ERR PATCH indicates a failed preflight rather than an installed file; inspect its diagnostic suffix. An ambiguous END timeout is not proof of failure or success: inspect HDSTATUS before retrying. Do not downgrade with unresolved pending/journal files. The journal attempts recovery but cannot guarantee protection from torn sectors, FAT corruption or physical SD failure.

## Build and test status

GitHub CI for [54749f1](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/runs/49226771300) passed host regression tests, the production C validator using emulated FatFs, Atari utility generation, firmware compilation and Windows packaging. Physical native browsing and serial staging have been demonstrated; an operator screenshot reports HD APPLIED after a restart. Byte-for-byte installed-file verification and physical interruption/recovery tests are not established by that screenshot or CI. D4 write support remains experimental. D1–D3 writes and automatic reboot remain future work.

```powershell
powershell -ExecutionPolicy Bypass -File PICO/tools/build_pc_suite.ps1 -Minor 5 -Patch 3 -BuildDir build-pc-053 -ExperimentalHDWrite -WindowsExe
```

The experimental write switch is OFF by default. The GUI-only completion change does not require flashing firmware again. See [V0.5.3 technical notes](pc-hd-053.md), [REBOOT.XEX](../atari/bwtools/reboot/README.md) and [legacy CLI deployment](pc-deploy.md). The original SD TRANSFER and Atari IMPORT2/EXPORT2 facilities remain available for standalone exchange between Ataris.

## V0.5.7 / File Manager V0.4.5 commissioning candidate

Select D2, D3 or D4 and refresh before uploading to an existing directory. The GUI advertises only the writable units returned by HDCAPS. Confirm a verified backup of the selected partition and close all Atari files. Explicit overwrite defaults to No. Only one staged transaction may be pending across all drives. PCSYNC or the established dual cold restart is required; verify files after restart. D1 and D8 remain serial read-only. Legacy D4 journals retain PHDJ051 magic; D2 and D3 use distinct CRC-protected PHDJ0572/PHDJ0573 tags. Firmware checks the tag against the HDBEGIN unit and recovers using the persisted tag. Do not downgrade with unresolved journals. No native mkdir/delete/rename or mounted image replacement. Keep a full SD backup and test on disposable media. Physical validation of D2/D3 remains pending; earlier D4 rollback test applies only to V0.5.5.

Build: `powershell -ExecutionPolicy Bypass -File PICO/tools/build_pc_suite.ps1 -Minor 5 -Patch 7 -BuildDir build-pc-057-multidrive -ExperimentalHDWrite -Terminal -WindowsExe`.

### Windows COM-port startup framing (15 December 2026)

Operator observed first `PING: ERR FRAME`, then `HD IDLE` on repeating the status command. The firmware discards invalid frames; the precise source of the initial error is unconfirmed. The shared Windows exchange routine now retries only `PING` expecting `PICO-PC 2` after an explicit `ERR FRAME`, up to three total attempts, with a 50 ms delay. No timeout or mutating-command retry is added. Applies to source CLI and newly packaged Windows clients; no firmware update required for this host fix. Persistent frame errors still fail visibly.
