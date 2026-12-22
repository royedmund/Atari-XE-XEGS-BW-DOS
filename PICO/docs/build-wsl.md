# Build BW-DOS and Pico 2 W firmware from Windows

Run the following commands **one line at a time** in PowerShell. The
[PowerShell wrapper](../../Build-WSL.ps1) locates the
[Bash builder](../../Build-XEGS.sh) beside it and runs it in your default
WSL distribution. Both scripts and the annotated examples ship in the
repository. No separate ZIP or remarks patch is needed.

## Start here

For an existing clean checkout on main, update it first. Keep any local
work. If Git reports conflicting edits or untracked scripts, stop and
use a separate checkout for the build.

```powershell
git -C 'D:\Downloads\Atari-XE-XEGS-BW-DOS' pull --ff-only origin main
```

For a new installation, use the following command with an unused destination.

```powershell
git -c core.autocrlf=false clone --branch main https://github.com/royedmund/Atari-XE-XEGS-BW-DOS.git 'D:\Downloads\Atari-XE-XEGS-BW-DOS'
```

The examples below assume this checkout. Change the directory if needed.

```powershell
Set-Location 'D:\Downloads\Atari-XE-XEGS-BW-DOS'
```

## Set up Ubuntu in WSL once

Use a WSL distribution that can access D: at `/mnt/d`. Check the default
distribution with `wsl --list --verbose`. These package commands target
Ubuntu 24.04. They install Linux tools inside that distribution.

```powershell
wsl -u root -- bash -c 'apt-get update && apt-get install -y build-essential gcc-arm-none-eabi libnewlib-arm-none-eabi libstdc++-arm-none-eabi-newlib cmake ninja-build python3 python3-venv python3-pip nodejs git ca-certificates libusb-1.0-0-dev pkg-config'
```

```powershell
wsl --exec bash -c 'python3 -m venv ~/xegs-venv && ~/xegs-venv/bin/python3 -m pip install py65==1.2.0'
```

```powershell
wsl --exec which node python3 gcc arm-none-eabi-gcc cmake ninja git
```

The builder selects `~/xegs-venv` automatically. Node.js runs the RMTMIDI
generator during disk packaging. The first firmware build needs network
access for Pico SDK 2.3.0, pico_fatfs at `417fca7`, submodules and picotool.
Allow time for downloads and compilation. The default shared dependency
cache is `D:\Downloads\XEGS-builds\WSL\deps`. Existing Linux SDK locations
can be selected via `PICO_SDK_PATH` and `PICO_FATFS_PATH`.

## Build

```powershell
.\Build-WSL.ps1 -Full
```

| PowerShell | Bash | What runs |
|---|---|---|
| `-Full` | `--full` | Both firmware variants, applications, SDK, disk and tests. Default. |
| `-Apps` | `--apps` | Generate applications, BASIC listings and SDK. |
| `-Image` | `--image` | Build applications, create a fresh four-volume disk and verify the image manifest. |
| `-Test` | `--test` | Build the image and run Python, 6502 and host C tests without cross-compiling firmware. |
| `-Firmware` | `--firmware` | Compile and package Standard and VGA8 for the Pico 2 W. |

Choose one mode. Add `-Clean` to remove this run's temporary working files
after success. Used alone, it runs a full build with cleanup. From Linux
use `bash Build-XEGS.sh --test --clean` in the repository root.

The builder copies local source files, including uncommitted edits, into
a unique working directory. The printed Git revision identifies the base
commit. It cannot describe local changes. The VGA patch applies only to
the staged source after the standard firmware build.

## Locate and check the results

Each run prints its directory under `D:\Downloads\XEGS-builds\WSL`.
Open its `build.log` and look for `PASS full verified release` before using
a full build. The final check reads back the SHA-256 sums. A directory
left behind after an error may contain incomplete output.

| File or folder under release | Purpose |
|---|---|
| `VGAGAIA.COM` | [GAIA rig](vgagaia.md), requires the 0.7.42 VGA8 firmware. |
| `VGA8/` | RGB111 firmware for the [eight-colour board](../experimental/VGA/wiring.md). |
| `Standard/` | Separate firmware without the experimental VGA overlay. |
| `PICOHD.IMG`, `MANIFEST.json` | Fresh 67,107,216-byte disk and partition/file hashes. |
| `SD-Extras.zip` | Optional MIDI, tutor and configuration examples. |
| `SDK/`, `MANDEL.LST`, `MANDEL.6502.txt` | API files, Atari BASIC example and PC reading copy. |
| `SHA256SUMS` | Check from the release directory in WSL with `sha256sum -c SHA256SUMS`. |

Both firmware folders contain `ATARISIO.UPD` and `atari_sio_updater.uf2`
for version **0.7.42**. Building never flashes the board or writes the SD
card. Keep your working firmware and back up any populated image. Read
the [update and recovery guide](pcsync-update.md) before replacing firmware.

## If a build stops

- **Script missing** — verify that both scripts are beside `package_xegs.py`.
  The wrapper can also be called by absolute path from PowerShell.
- **Missing node** — check `wsl --exec node --version`. Install Ubuntu's
  `nodejs` package and rerun the build.
- **Cannot open a .pio file** — look for Windows `pioasm.exe` or
  `picotool.exe` receiving Linux paths. The wrapper's Bash script selects
  Linux tools for firmware, avoids the CMake package registry and checks
  Ninja commands before compilation. Use a fresh run after changing tools.
- **Patch file mode warnings** — Windows mounts may report executable bits
  on regular files. A successful patch check and final PASS distinguish
  these warnings from a failed patch or failed build.

## Verification record

On 22 December 2026 the [0.7.42 VGA8 trial](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/runs/50946699225) passed the GitHub Actions build and host tests. Its update package, UF2 and clean disk were checked before hardware testing. The current full build includes 17 standalone COM files. Use the VGA8 folder for VGAGAIA. The Standard folder has no VGA support.

On 21 December 2026 the Windows/WSL full build based on `857dfee` with
the remarks changes and corrected scripts reached the final verified
release message. This covered both firmware variants, 16 standalone
applications, both BASIC listings, the disk image and regression tests.
The previously observed VGA8 colour test used firmware 0.7.41. The new
binaries and expanded BASIC listings still need a physical hardware run.
