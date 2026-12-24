#!/usr/bin/env bash
# Atari XE/XEGS, Pico 2 W, RGB111 firmware 0.7.43. Never access removable media.
set -euo pipefail
src=$(cd -- "$(dirname -- "$0")" && pwd -P)
root=${XEGS_BUILD_ROOT:-/mnt/d/Downloads/XEGS-builds/WSL}
mode= clean=no
for arg in "$@"; do
    case "$arg" in
        --full|--apps|--test|--image|--firmware)
            [[ -z $mode ]] || { echo 'Choose one mode'; exit 2; }
            mode=${arg#--} ;;
        --clean) clean=yes ;;
        *) echo 'Use --full, --apps, --image, --test or --firmware. Add --clean to discard this run’s staging files.'; exit 2 ;;
    esac
done
mode=${mode:-full}
[[ -f "$src/package_xegs.py" && -f "$src/PICO/experimental/VGA/firmware.patch" ]] || { echo 'Place both scripts in the repository root.'; exit 1; }
[[ $root = /* ]] || { echo 'Use an absolute build directory'; exit 1; }
mkdir -p "$root"
run=$(mktemp -d "$root/$(date +%Y%m%d-%H%M%S)-$mode-XXXXXX")
echo "Build directory $run"
exec > >(tee "$run/build.log") 2>&1
trap 'echo "FAILED at line $LINENO. See $run/build.log" >&2' ERR
out=$run/release
mkdir -p "$run"/{stage,tmp,bin} "$out"
export TMPDIR="$run/tmp" PYTHONDONTWRITEBYTECODE=1
if [[ -x "$HOME/xegs-venv/bin/python3" ]]; then export PATH="$HOME/xegs-venv/bin:$PATH"; fi
echo "Source $src"
git -C "$src" rev-parse HEAD || echo 'Working files without Git revision'
# Copy the current working files, including local edits, without touching the checkout.
cp -r "$src"/{PICO,DISKS,*.py} "$run/stage/"
cd "$run/stage"
python3 - <<'PY'
from pathlib import Path
# Git for Windows may have expanded CRLF. Leave binary Atari files untouched.
for p in Path('.').rglob('*'):
    if p.suffix in ('.py','.patch','.h','.c','.md','.json','.txt','.pio','.cmake') and p.is_file():
        data=p.read_bytes()
        if b'\r\n' in data: p.write_bytes(data.replace(b'\r\n',b'\n'))
PY
# Make sure child scripts that invoke python also use the selected interpreter.
ln -s "$(command -v python3)" "$run/bin/python" 2>/dev/null || true
if ! command -v python >/dev/null; then export PATH="$run/bin:$PATH"; fi
vga=PICO/experimental/VGA
if [[ $mode != firmware ]]; then
    if [[ $mode != apps ]]; then
        command -v node >/dev/null || { echo "Install nodejs in WSL to package the disk"; exit 1; }
    fi
    python3 -c "from importlib.metadata import version; assert version('py65')=='1.2.0', 'Install py65==1.2.0 in ~/xegs-venv'"
    python3 PICO/tools/pico_protocol.py
    python3 PICO/tools/pico_protocol.py --out "$out/SDK"
    python3 PICO/tools/build_mandel.py
    python3 PICO/tools/build_media.py --out PICO/atari/media
    cp PICO/atari/demos/mandelbrot/{MANDEL.*,mandel.bas.txt,mandel.png} "$out/"
    cp PICO/atari/demos/mandelbrot/README.md "$out/MANDEL.md"
    cp PICO/atari/media/*.COM "$out/"
    python3 PICO/tools/build_jukebox.py "$out/VGAPLAY.COM" --vga
    python3 PICO/tools/build_term80.py "$out"
    python3 "$vga/build.py" "$out/VGAMUSIC.COM" --tree-random
    python3 "$vga/build.py" "$out/VGAGAIA.COM" --gaia
    python3 "$vga/build.py" "$out/VGASAA.COM" --saa
    cp "$vga/M2SPRE.CFG" PICO/docs/vgasaa.md "$out/"
    # Keep the optional SC-55 restore file separate from playable MIDI songs.
    cp "$vga"/{GAIARIG.MID,SC55ON.SYX} PICO/docs/vgagaia.md "$out/"
    python3 "$vga/build.py" "$out/VGAMULTI.COM" --tree-random --multi
    (cd "$out" && python3 "$run/stage/PICO/tools/build_vga8diag.py")
    # Package the fresh binaries, never stale COM files from an old checkout.
    for client in "$vga"/clients/*.COM; do cp "$out/${client##*/}" "$client"; done
    for client in PICO/atari/media/*.COM; do cmp "$out/${client##*/}" "$client"; done
    if [[ $mode != apps ]]; then
        python3 package_xegs.py kit --gfx --media
        cp kit/{PICOHD.IMG,MANIFEST.json,SD-Extras.zip} "$out/"
        export BW_IMAGE="$out/PICOHD.IMG"
        python3 - <<'PY'
import json,hashlib,os
from pathlib import Path
p=Path(os.environ['BW_IMAGE'])
m=json.loads((p.parent/'MANIFEST.json').read_text())
digest=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
assert p.stat().st_size==67107216 and digest(p)==m['image_sha256']
apps=list(p.parent.glob('*.COM'))
assert len(apps)==18
for f in apps+[p.parent/'MANDEL.LST',p.parent/'SDK/PICOBUS.LST']:
    assert [v for k,v in m['D2'].items() if k.endswith('>'+f.name)]==[digest(f)],f
print('Verified fresh image, 18 applications and both BASIC listings')
PY
    fi
fi
if [[ $mode == full || $mode == test ]]; then
    for t in PICO/tests/test_{protocol,realtime,timesync,pico_ui,dual,midimon,jukebox,vgaplay}.py PICO/atari/demos/mandelbrot/test_mandel.py PICO/atari/media/test_media.py; do python3 "$t"; done
fi
# Use the same dependency versions as the VGA8 CI job. Cache separately
# from the Windows SDK. Clone only missing dependencies, never reset a checkout.
dependency() {
    local repo=$1 rev=$2 dir=$3
    if [[ ! -e $dir ]]; then
        git clone --no-checkout "https://github.com/$repo.git" "$dir"
        git -C "$dir" checkout --detach "$rev"
        git -C "$dir" submodule update --init --recursive --depth 1
    fi
    [[ -f "$dir/CMakeLists.txt" ]] || { echo "Invalid dependency $dir"; exit 1; }
    if [[ -d $dir/.git ]]; then
        [[ $(git -C "$dir" rev-parse HEAD) == "$(git -C "$dir" rev-parse "$rev^{commit}")" ]] || { echo "Expected $rev in $dir"; exit 1; }
    fi
}
firmware() {
    local name=$1 b="$run/fw-$1"
    mkdir -p "$out/$name"
    echo "Compiling $name"
    # WSL inherits Windows PATH entries. CMake can load their package
    # files and pass Linux paths to a Windows .exe. Keep this change
    # local to the firmware function, including its child processes.
    local PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
    if [[ -x "$HOME/xegs-venv/bin/python3" ]]; then PATH="$HOME/xegs-venv/bin:$PATH"; fi
    export PATH
    local CMAKE_PREFIX_PATH= CMAKE_PROGRAM_PATH= pioasm_DIR= picotool_DIR=
    local pioasm_ROOT= picotool_ROOT= PICOTOOL_FETCH_FROM_GIT_PATH=
    export CMAKE_PREFIX_PATH CMAKE_PROGRAM_PATH pioasm_DIR picotool_DIR
    export pioasm_ROOT picotool_ROOT PICOTOOL_FETCH_FROM_GIT_PATH
    cmake -S PICO/firmware -B "$b" -G Ninja \
        -DCMAKE_FIND_USE_PACKAGE_REGISTRY=OFF -DCMAKE_IGNORE_PREFIX_PATH=/mnt/c \
        -DPICOTOOL_FORCE_FETCH_FROM_GIT=ON -DPICOTOOL_FETCH_FROM_GIT_PATH="$run/picotool-native" \
        -DPICO_BOARD=pico2_w -DPICO_FATFS_PATH="$PICO_FATFS_PATH" \
        -DATARI_FW_MAJOR=0 -DATARI_FW_MINOR=7 -DATARI_FW_PATCH=43 \
        -DATARI_HD_ROLLBACK_TEST=OFF -DATARI_SMF_RAW_SYSEX=OFF \
        -DATARI_{BUILD_UPDATER,UPDATE_FLASH,UPDATE_TBYB,DISK_WRITE,SD_PLAYER,TRACKER,FOUR_DRIVES,PICOHD,MIDIMON,GAIA_STUDIO,FILE_TRANSFER,HD_EXPERIMENTAL_WRITE}=ON
    # Inspect Ninja commands before running the first PIO generator.
    if grep -iEq '(pioasm|picotool)\.exe' "$b/build.ninja"; then
        echo "Unexpected Windows tools in $b/build.ninja"
        return 1
    fi
    cmake --build "$b" --target atari_sio_updater --parallel 4
    arm-none-eabi-size "$b/atari_sio_updater.elf"
    cp "$b/atari_sio_updater.uf2" "$out/$name/"
    python3 PICO/tools/package_wifi.py "$b/atari_sio_updater.bin" "$out/$name/ATARISIO.UPD"
    python3 - "$out/$name/ATARISIO.UPD" <<'PY'
import sys,hashlib
from pathlib import Path
data=Path(sys.argv[1]).read_bytes()
assert data[:12]==b'ATUP2350\x00\x07\x2b\x01'
assert int.from_bytes(data[12:16],'little')==len(data)-48
assert hashlib.sha256(data[48:]).digest()==data[16:48]
PY
}
if [[ $mode == full || $mode == firmware ]]; then
    command -v arm-none-eabi-gcc
    mkdir -p "$root/deps"
    export PICO_SDK_PATH="${PICO_SDK_PATH:-$root/deps/pico-sdk}"
    export PICO_FATFS_PATH="${PICO_FATFS_PATH:-$root/deps/pico_fatfs}"
    dependency raspberrypi/pico-sdk 2.3.0 "$PICO_SDK_PATH"
    dependency elehobica/pico_fatfs 417fca7fa519a915a7a697e3edf7b9a183243eaa "$PICO_FATFS_PATH"
    firmware Standard
fi
# Apply the overlay only in the disposable source copy, after the standard build.
if [[ $mode == firmware || $mode == test || $mode == full ]]; then
    git apply --check "$vga/firmware.patch"
    git apply "$vga/firmware.patch"
fi
if [[ $mode == full || $mode == test ]]; then
    for t in PICO/tests/{test_music_clip,test_update_stage,realtime_test,midi_rx_test,wifi_console_test,test_wide_delta}.c "$vga"/test_{gfx,gfx_service,music_service,net_command,sc55,sc55_video,route,gaia,multi_video,meters,vgaplay_video,font,terminal}.c; do
        extra=()
        case $t in *test_font.c|*test_terminal.c|*wifi_console_test.c|*test_wide_delta.c) extra=(PICO/firmware/wifi/console.c);; esac
        cc -std=c11 -Wall -Wextra -Werror -fsanitize=undefined -IPICO/firmware -IPICO/firmware/wifi "$t" "${extra[@]}" -o "$run/bin/check"
        "$run/bin/check"
    done
    for t in "$vga"/test_{music,multi,random,gaia_song,saa,terminal_client,video_timing,random_sd}.py PICO/tests/test_{jukebox_stream,jukebox_folders,multi_player,multi,telnet80}.py PICO/tools/test_vga8diag.py; do python3 "$t"; done
fi
if [[ $mode == full || $mode == firmware ]]; then firmware VGA8; fi
(cd "$out" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum >SHA256SUMS && sha256sum --check --quiet SHA256SUMS)
# Clean only working files created by this invocation. Keep every release.
if [[ $clean == yes ]]; then rm -rf -- "$run"/{stage,tmp,bin,fw-Standard,fw-VGA8,picotool-native}; fi
echo "PASS $mode verified release $out"
