"""Pico 2 W offline release builder. Never flash hardware or edit the source image."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
TOOLS = ROOT/'PICO/tools'
sys.path.insert(0, str(TOOLS))
import picohd_v003 as hd
import build_wifi
import build_piano_tutor
import build_song_tutor
import build_chord_tutor
import build_rd6_test
import multi_demos
from pc_upload import check_package
from package_wifi import package

VERSION = (0, 7, 19)
SDK = '2.3.0'
FAT = '417fca7fa519a915a7a697e3edf7b9a183243eaa'


def run(*args):
    subprocess.run(list(map(str, args)), cwd=ROOT, check=True)


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    if path.read_bytes() != data:
        raise IOError(str(path))


def disks(out, work, base):
    apps = work/'apps'
    hd.build(apps)
    raw = base.read_bytes() if base else hd.fresh()
    image, info = hd.migrate(raw, apps)
    parts = hd.split(image)
    dev = hd.volume(parts[1], 1)
    expected = hd.inventory(dev)
    writer = hd.ImageWriter(dev)
    for stem in build_wifi.APPS:
        name = stem+'.COM'
        data = build_wifi.build(stem)
        hd.xex(data)
        key = ('COMMS', name)
        if expected.get(key) != hd.sha(data):
            writer.add(['COMMS'], name, data, overwrite=key in expected)
        expected[key] = hd.sha(data)
        info['apps']['D2:>COMMS>'+name] = dict(source='suite', bytes=len(data), sha256=hd.sha(data))
    parts[1] = hd.apply(parts[1], writer, 1)
    dev = hd.volume(parts[1], 1)
    image = hd.pack(parts)
    if (hd.inventory(dev) != expected or hd.split(image) != parts or
            parts[2:] != hd.split(raw)[2:] or (base and base.read_bytes() != raw)):
        raise ValueError('Image validation failed')
    for folder in hd.FOLDERS:
        for name, data in hd.contents(dev, [folder]).items():
            if name.endswith('.COM'):
                put(out/'D2'/folder/name, data)
    put(out/'SD/PICOHD.IMG', image)
    for name, data in zip(hd.LABELS, parts):
        put(out/'partitions'/(name+'.ATR'), data)
    info.update(source=hd.sha(raw) if base else 'Clean BW-DOS 1.5',
                image_sha256=hd.sha(image), partitions=list(map(hd.sha, parts)))
    put(out/'MANIFEST.json', json.dumps(info, indent=2).encode())
    for name, data in build_song_tutor.demo_files().items():
        put(out/'SD/MIDI'/name, data)
    put(out/'SD/MIDI/RD6TEST.MID', build_rd6_test.build())
    multi_demos.write(out/"SD/MIDI")
    for name, data in build_chord_tutor.demo_files().items():
        put(out/'SD/TUTOR'/name, data)
    put(out/'SD/TUTOR/PTDEMO.MID', build_piano_tutor.demo_midi())
    for folder in ('TEMP','UPDATE','TRANSFER','DISKS'):
        (out/'SD'/folder).mkdir(exist_ok=True)
    put(out/'SD/WIFI.CFG.example', (ROOT/'PICO/firmware/wifi/WIFI.CFG.example').read_bytes())
    print(len(info['apps']), 'rebuilt commands, D3/D4 verified')


def dependency(cache, name, repo, ref):
    path = cache/name
    if not path.exists():
        with tempfile.TemporaryDirectory(dir=cache) as td:
            tmp = Path(td)/name
            run('git','init','-q',tmp)
            run('git','-C',tmp,'remote','add','origin','https://github.com/'+repo+'.git')
            run('git','-C',tmp,'fetch','--depth=1','origin',ref)
            run('git','-C',tmp,'checkout','--detach','FETCH_HEAD')
            run('git','-C',tmp,'submodule','update','--init','--recursive','--depth=1')
            tmp.rename(path)
    def git(*args):
        return subprocess.check_output(['git','-C',path,*args], text=True).strip()
    if git('rev-parse','HEAD') != git('rev-parse','FETCH_HEAD^{commit}') or git('status','--porcelain','-uno'):
        raise RuntimeError('Check modified dependency '+str(path))
    return path


def firmware(out, work, cache):
    sdk = dependency(cache,'sdk-'+SDK,'raspberrypi/pico-sdk',SDK)
    fat = dependency(cache,'fat-'+FAT[:10],'elehobica/pico_fatfs',FAT)
    os.environ['PICO_SDK_PATH'] = str(sdk)
    build = work/'fw'
    options = 'BUILD_UPDATER UPDATE_FLASH DISK_WRITE SD_PLAYER TRACKER FOUR_DRIVES PICOHD MIDIMON GAIA_STUDIO FILE_TRANSFER HD_EXPERIMENTAL_WRITE'
    cfg = ['cmake','-S',ROOT/'PICO/firmware','-B',build]
    run(*cfg,'-G','Ninja','-DPICO_BOARD=pico2_w','-DPICO_FATFS_PATH='+fat.as_posix(),
        '-DPICO_SDK_PATH='+sdk.as_posix(),'-DCMAKE_EXPORT_NO_PACKAGE_REGISTRY=ON',
        *['-DATARI_'+key+'=ON' for key in options.split()],
        *['-DATARI_FW_'+key+'='+str(v) for key,v in zip(('MAJOR','MINOR','PATCH'),VERSION)],
        '-DATARI_UPDATE_TBYB=OFF','-DATARI_HD_ROLLBACK_TEST=OFF','-DATARI_SMF_RAW_SYSEX=OFF')
    target = ['cmake','--build',build,'--target','atari_sio_updater']
    run(*target)
    put(out/'BOOTSEL/PICO2W.UF2',(build/'atari_sio_updater.uf2').read_bytes())
    exe = 'picotool.exe' if os.name=='nt' else 'picotool'
    tool = next((p for p in build.rglob(exe) if p.is_file() and os.access(p,os.X_OK)),None) or shutil.which(exe)
    if not tool:
        raise RuntimeError('picotool is required to generate PARTITION.UF2')
    run(tool,'partition','create',ROOT/'PICO/firmware/wifi/partitions.json',out/'BOOTSEL/PARTITION.UF2')
    run(*cfg,'-DATARI_UPDATE_TBYB=ON')
    run(*target)
    put(out/'SD/UPDATE/ATARISIO.UPD', package((build/'atari_sio_updater.bin').read_bytes()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    parser.add_argument('--base',type=Path)
    parser.add_argument('--firmware',type=Path,help='Repackage a verified Pico 2 W release instead of compiling')
    parser.add_argument('--path-image',action='store_true',help='Build and test v004 with PATH.SYS')
    parser.add_argument('--image-only',action='store_true',help='Skip firmware and desktop packaging')
    parser.add_argument('--from-scratch', action='store_true', help='Use only repository BW-DOS masters and compile firmware from source')
    args = parser.parse_args()
    if args.from_scratch and (args.base or args.firmware):
        parser.error('--from-scratch cannot reuse a base image or firmware kit')
    if args.path_image and not args.base and not args.from_scratch:
        parser.error('--path-image needs a backed-up PICOHD.IMG or ZIP')
    if args.image_only and args.firmware:
        parser.error('Cannot combine --image-only and --firmware')
    target = args.output.resolve()
    if os.name=='nt':
        for path in [ROOT,target,args.base,args.firmware,Path(tempfile.gettempdir())]:
            if path and Path('D:/downloads') not in path.resolve().parents:
                raise ValueError('Expected paths beneath D:/downloads')
    if target.exists():
        raise FileExistsError(target)
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as td:
        work = Path(td)
        out = work/'release'
        if args.from_scratch:
            print('Creating D1-D4 from repository BW-DOS 1.5 master ATRs', flush=True)
            args.base = work/'masters.img'
            put(args.base,hd.fresh())
        if args.path_image:
            from build_path_image import generate
            generate(args.base.resolve(),out)
            image = out/'SD/PICOHD.IMG'
            for test in ('bw_path','timesync','dark'):
                subprocess.run([sys.executable,'-B',ROOT/'PICO/tests'/('test_'+test+'.py')],
                               cwd=ROOT,env=dict(os.environ,BW_IMAGE=str(image)),check=True)
            # Keep a verified disk even if the separate SDK build fails.
            verified=target.parent/'verified-image'/target.name/'PICOHD.IMG'
            if verified.exists():
                raise FileExistsError(verified)
            put(verified,image.read_bytes())
            print('PASS verified startup image',verified,hd.sha(image.read_bytes()),flush=True)
        else:
            disks(out,work,args.base)
        if args.from_scratch:
            image = out/'SD/PICOHD.IMG'
            parts = hd.split(image.read_bytes())
            masters = hd.split(args.base.read_bytes())
            if parts[2:] != masters[2:]:
                raise ValueError('Unexpected D3/D4 content')
            for idx, part in enumerate(parts):
                hd.Writer(hd.volume(part,idx)).validate()
            dev = hd.volume(parts[1],1)
            for folder in hd.FOLDERS:
                files = hd.contents(dev,[folder])
                if not files:
                    raise ValueError('Empty command directory '+folder)
                for name,data in files.items():
                    hd.xex(data)
                    if (out/'D2'/folder/name).read_bytes()!=data:
                        raise ValueError('D2 readback mismatch '+name)
                print('Verified',folder,len(files),'commands',flush=True)
            if args.path_image:
                # Both variants use only the pristine repository masters.
                parts[0] = masters[0]
                put(out/'Minimal/PICOHD.IMG',hd.pack(parts))
        if not args.image_only:
            if args.firmware:
                for name in ('BOOTSEL/PICO2W.UF2','BOOTSEL/PARTITION.UF2','UPDATE/ATARISIO.UPD'):
                    put(out/('SD' if name.startswith('UPDATE/') else '')/name,(args.firmware/name).read_bytes())
            else:
                firmware(out,work,target.parent)
            data = (out/'SD/UPDATE/ATARISIO.UPD').read_bytes()
            if check_package(data,(0,0,0))!=VERSION:
                raise ValueError('Wrong update version')
            for path in (out/'BOOTSEL').glob('*.UF2'):
                d = path.read_bytes()
                if not d or len(d)%512 or any(d[i:i+8]!=b'UF2\nWQ]\x9e' for i in range(0,len(d),512)):
                    raise ValueError('Invalid UF2 '+path.name)
                if path.name=='PICO2W.UF2' and b'ATARISIO-W235'+bytes(VERSION) not in b''.join(d[i+32:i+288] for i in range(0,len(d),512)):
                    raise ValueError('Wrong board or version')
        checks = ''.join(hd.sha(p.read_bytes())+'  '+p.relative_to(out).as_posix()+'\n'
                         for p in sorted(out.rglob('*')) if p.is_file())
        put(out/'SHA256SUMS.txt',checks.encode())
        out.rename(target)
    print('PASS',target)

if __name__=='__main__':
    main()
