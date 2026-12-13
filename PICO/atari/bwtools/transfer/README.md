# IMPORT2 V0.3 — confirmed destination overwrite

Based on the original V0.2 BW-DOS transfer source. Existing protocol, drive selection (2–4 or 8), filename validation, progress display and byte counts remain unchanged. EXPORT2 remains V0.2, byte-for-byte identical to the supplied V0.2 binary.

When the Atari destination exists, IMPORT2 closes the read-only probe and asks `Destination exists. Overwrite (Y/N)?`. Enter Y or N and RETURN (lowercase accepted). Invalid or empty input re-prompts. N leaves the destination intact and does not open a Pico file transfer. Y opens the SD source first and only then opens the Atari destination for output (CIO mode 8). An SD-source open failure therefore does not truncate the original file. Other probe errors are not treated as missing files. The overwrite is not transactional: a later read/write/close failure or power loss can leave a partial file. Back up important destinations before overwriting.

No firmware or PICOHD image changes. To install, use the old IMPORT2 to import IMPNEW.XEX (a byte-identical alias) into D2:>TOOLS>, then run IMPNEW and import IMPORT2.XEX from /TRANSFER into the same directory, confirming Y. Keep a backup of the old utility and verify the destination directory before importing. Alternatively use an offline disk editor on a backup image.

Build from the repository root:

    python .\PICO\atari\bwtools\transfer\test_transfer.py
    python .\PICO\atari\bwtools\transfer\build_transfer.py .\build-xfer-v03

Tests run successfully against generated 6502 instructions with mocked CIO and SIO: Y/y replacement (including shorter and empty files), N/n preserving the original, invalid answer retry, D8 overwrite, source-open failure, destination probe/close/write-open errors, partial-transfer warning, original binary transfer sizes, progress, export refusal and failed SIO cleanup. Physical Atari/BW-DOS and emulator validation remain pending.
