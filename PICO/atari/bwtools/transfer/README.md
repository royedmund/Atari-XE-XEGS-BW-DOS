# IMPORT2.COM V0.5

IMPORT2 uses the blue PICO UI palette, inverse title and key hints, and solid ATASCII blocks. **Every successful import cold-starts the Atari** after a 60-frame completion message. Save other work first. The Pico stays powered. Cancelling or encountering an error restores the previous colours and returns to DOS. EXPORT2 and XFERSYNC retain their existing behaviour.

When the Atari destination exists, IMPORT2 closes its read-only probe and asks `FILE EXISTS  /  OVERWRITE?`. Y or y followed by RETURN replaces it; N, n or RETURN alone cancels and retains the original. Other input re-prompts. No transfer session opens on cancellation. Y opens the SD source before truncating the destination. Overwrite is not transactional: a later read/write/close failure or power loss can leave a partial file, so back up important files.

The copy screen shows a 16-cell proportional progress bar and exact accepted byte count. IMPORT2 reads the file size from the existing $67 TRANSFER directory listing, before opening the source. If size is unavailable, older firmware or a listing failure falls back to a cycling activity marker and byte count. The final cell fills only after destination close and successful transfer FINISH. EXPORT2 keeps its previous activity display.

## Install

Download the IMPORT2-COM artifact from the [transfer workflow](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/import2.yml). Back up the image and replace `D2:>TOOLS>IMPORT2.COM` using the offline File Manager. Alternatively, use the existing importer to copy `IMPNEW.COM` from SD /TRANSFER into the current D2 TOOLS directory, then run IMPNEW to import IMPORT2.COM there. The two programs are identical. Avoid overwriting the running program.

Build from repository root:

    python PICO/atari/bwtools/transfer/test_transfer.py
    python PICO/atari/bwtools/transfer/build_transfer.py build-xfer-v05

The mocked instruction-level tests cover Y/y, N/n and default RETURN, invalid responses, source and destination failures, byte counts, proportional progress, fallback activity, and commit-only completion. Physical BW-DOS validation is pending. No firmware or disk-image update is required.
