# IMPORT2 V0.4 — default-No overwrite and proportional copy progress

The existing Atari transfer protocol and firmware remain unchanged. EXPORT2 remains V0.2 and XFERSYNC remains new-files-only.

When the Atari destination exists, IMPORT2 closes its read-only probe and asks `Destination exists. Overwrite Y/[N]?`. Y or y followed by RETURN replaces it; N, n or RETURN alone cancels and retains the original. Other input re-prompts. No transfer session opens on cancellation. Y opens the SD source before truncating the destination. Overwrite is not transactional: a later read/write/close failure or power loss can leave a partial file, so back up important files.

The copy screen shows a 16-cell proportional progress bar and exact accepted byte count. IMPORT2 reads the file size from the existing $67 TRANSFER directory listing, before opening the source. If size is unavailable, older firmware or a listing failure falls back to a cycling activity marker and byte count. The final cell fills only after destination close and successful transfer FINISH. EXPORT2 keeps its previous activity display.

## Install

Download the latest IMPORT2-XEX build artifact from the [transfer workflow](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/import2.yml). The [V0.4.8 archive](../../releases/0.4.8/) retains IMPORT2 V0.3, EXPORT2 V0.2 and their checksums. For a historical self-update, copy the archived IMPORT2.XEX as IMPNEW.XEX. Use the workflow artifact or local build for V0.4. The artifact includes IMPORT2.XEX and byte-identical IMPNEW.XEX for self-update. Using the existing utility, import IMPNEW.XEX into D2:>TOOLS>, then run IMPNEW to import the new IMPORT2.XEX from /TRANSFER into that same directory, confirming Y. Keep a backup and verify the destination directory. Do not overwrite a running utility directly.

Build from repository root:

    python PICO/atari/bwtools/transfer/test_transfer.py
    python PICO/atari/bwtools/transfer/build_transfer.py build-xfer-v04

The mocked instruction-level tests cover Y/y, N/n and default RETURN, invalid responses, source and destination failures, byte counts, proportional progress, fallback activity, and commit-only completion. Physical BW-DOS validation is pending. No firmware or disk-image update is required.
