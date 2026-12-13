# Three-part PC serial commissioning
V0.4.8 source candidate. PCSTAT.XEX checks SIO device $6D command $66, protocol 2; it does not claim a PC cable is connected. IMPORT2 V0.3 receives PC uploads from /TRANSFER, EXPORT2 V0.2 sends Atari files to /TRANSFER (PC download not implemented yet). PICOUPD.XEX remains the confirmed Atari A/B installer.

## Windows
Install dependencies once:
    python -m pip install pyserial pyinstaller
From repository root:
    powershell -ExecutionPolicy Bypass -File PICO/tools/build_pc_suite.ps1 -WindowsExe
The script runs existing mock tests, regenerates Atari utilities, compiles and packages Pico firmware, and builds Windows GUI EXE. SDK 2.3.0, Ninja, GCC and local pico_fatfs required; use the established Windows toolchain. No SDK build or Windows EXE has been verified here.
Outputs: build-pc-048/ATARI/{IMPORT2,EXPORT2,PCSTAT,PICOUPD}.XEX, build-pc-048/UPDATE/ATARISIO.UPD, build-pc-048/WINDOWS/PicoSIOManager.exe. Alternatively run Python GUI without packaging:
    python PICO/tools/pc_manager.py
Keep Atari idle during transfer; use Test connection first, then upload TEST.XEX, then run IMPORT2 to D4. Future firmware version must be higher than installed, e.g. use -Patch 9 -BuildDir build-pc-049. First installation of serial firmware requires existing SD route. No automatic flashing. See pc-deploy.md for recovery and overwrite caveats.
