# PICOHD File Manager 1.0 for Windows x64

Extract the ZIP and run PICOHD-File-Manager.exe. This portable build is unsigned.
No installation, Pico connection or Python runtime is required.

## First use

1. Power down the Pico before removing its SD card. Copy PICOHD.IMG onto your PC.
   If your backup is zipped, extract it first. Keep the original backup.
2. Choose Open image and select the 67,107,216-byte PICOHD1 file. The manager
   validates all four BW-DOS drives. It does not open raw SD cards or ATR files.
3. Change folder on the left to choose a PC directory. On the right select D1
   through D4 and double-click folders. D1 SYSTEM allows reading and export only.
4. Select files with Ctrl or Shift. Copy to image stages imports. Copy to PC
   writes immediately and prompts before replacing files. Undo affects only
   unsaved image changes. Copy within image accepts an existing directory such
   as D2:>MUSIC or D4:>TEMP. New folder creates a directory on the current drive.
5. Use Save As with a new name for the first trial. The new file becomes active.
   Save checks for external changes, makes a verified timestamped .bak beside
   the image, then replaces and verifies it. Allow 150 MiB free for this.
6. Close the app. With the Pico off, put the chosen image on the SD card as
   PICOHD.IMG and safely eject the card. Never edit an image in use elsewhere.

## Files and shortcuts

Rename and Delete operate on image files. Delete prompts first. Directory
trees cannot be copied, renamed or deleted. Imports accept up to 8 MiB per
file, subject to available sectors. Use Atari names beginning with a letter,
up to eight letters or digits plus an optional extension of up to three.
Reserved device and transfer names are blocked. XEX → COM is on by default.
It checks the Atari executable structure and changes only the suffix.
Clear it for a byte-for-byte import under the original Atari filename.

Ctrl+O opens an image. Ctrl+S saves. Ctrl+Z undoes up to five unsaved batches.
Revert reloads from disk. Ctrl+Right imports and Ctrl+Left exports.
F2 renames an image file. Delete removes selected image files. Enter opens a
folder, Backspace goes up, and F5 refreshes the PC list.

## Development

From the repository root with Python 3.12 and Tk installed, run
`python PICO/tools/picohd_windows.py`. The Windows PICOHD File Manager workflow
tests the file operations and GUI with synthetic images, packages the EXE
and checks that it opens a test image. No personal disk data is distributed.
