# Three-part PC serial commissioning

> Historical V0.4.8 commissioning record. For current V0.5.3 / File Manager V0.4.3 instructions, see the [Windows transfer guide and limitations](windows-transfer.md). Native filesystem writes require a cold restart of BOTH Pico and Atari after successful staging; ordinary SD transfers do not. D4 only, experimental.

V0.4.8 source candidate. PCSTAT.XEX checks SIO device $6D command $66, protocol 2; it does not claim a PC cable is connected. IMPORT2 V0.3 receives PC uploads from /TRANSFER, EXPORT2 V0.2 sends Atari files to /TRANSFER (PC download not implemented yet). PICOUPD.XEX remains the confirmed Atari A/B installer.

## Windows
Install dependencies once:
    python -m pip install pyserial pyinstaller
From repository root:
    powershell -ExecutionPolicy Bypass -File PICO/tools/build_pc_suite.ps1 -WindowsExe
The script runs existing mock tests, regenerates Atari utilities, compiles and packages Pico firmware, and builds Windows GUI EXE. SDK 2.3.0, Ninja, GCC and local pico_fatfs required; use the established Windows toolchain. The GitHub Actions build for commit bcd0ba9 completed successfully (SDK firmware build, Atari client generation, Windows EXE packaging and mocked host tests). Local Windows execution and physical serial commissioning are tracked below.
Outputs: build-pc-048/ATARI/{IMPORT2,EXPORT2,PCSTAT,PICOUPD}.XEX, build-pc-048/UPDATE/ATARISIO.UPD, build-pc-048/WINDOWS/PicoSIOManager.exe. Alternatively run Python GUI without packaging:
    python PICO/tools/pc_manager.py
Keep Atari idle during transfer; use Test connection first, then upload TEST.XEX, then run IMPORT2 to D4. Future firmware version must be higher than installed, e.g. use -Patch 9 -BuildDir build-pc-049. First installation of serial firmware requires existing SD route. No automatic flashing. See pc-deploy.md for recovery and overwrite caveats.

## Windows UI commissioning — 14 December 2026 (AEDT)

- Operator screenshot confirms PicoSIO Manager V0.4.8 launched on Windows 11, with COM4 selected, file and Atari filename fields, TRANSFER destination, overwrite checkbox, Test connection and Upload buttons, and progress/status display visible.
- Initial visual review: PASS (operator feedback: "Looks great").
- Test connection: status displayed "Write timeout". COM4 selection alone does not establish that the Pico is connected or responding. Firmware installation, physical UART wiring, COM port identity and live communication remain to be verified.
- Actual file upload, overwrite and firmware deployment over serial are not yet validated.
- [Successful CI run 49117067008](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/runs/49117067008) · [Windows executable artifact](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/runs/49117067008/artifacts/16677706148) · [Firmware candidate](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/runs/49117067008/artifacts/16678155069).

### Next checkpoint

Confirm the installed Pico firmware is the protocol-2 candidate (V0.4.8), identify COM4 and verify the MAX3232/UART1 link. Probe at 115200 baud, 8N1, no flow control; expect PICO-PC 2 and FW 0.4.8. Then validate a disposable TEST.XEX upload to /TRANSFER and IMPORT2 into a writable Atari drive. Keep the Atari idle during transfer.

Proposed UI refinements (not implemented): explicit connection/device status, timestamped activity log, transfer statistics, persistent port/directory settings, offline simulation and keyboard accessibility. Retain the uncluttered interface. No firmware or client code changes at this checkpoint; keep the experimental branch separate from main until hardware commissioning passes.
