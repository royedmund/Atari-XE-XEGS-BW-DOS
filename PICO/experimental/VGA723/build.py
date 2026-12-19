import os,sys,subprocess,hashlib,struct,shutil
from pathlib import Path

here=Path(__file__).resolve().parent
work=Path(sys.argv[1]).resolve() if __name__=='__main__' else None
def run(*args):
    subprocess.run([str(x) for x in args],check=True,cwd=work)
def clone(name,repo,ref,sub=True):
    dest=work/name
    run('git','init','-q',dest)
    run('git','-C',dest,'remote','add','origin','https://github.com/'+repo+'.git')
    run('git','-C',dest,'fetch','--depth=1','origin',ref)
    run('git','-C',dest,'checkout','--detach','FETCH_HEAD')
    if len(ref)==40 and subprocess.check_output(['git','-C',dest,'rev-parse','HEAD'],text=True).strip()!=ref:
        raise RuntimeError('Wrong checkout')
    if sub:run('git','-C',dest,'submodule','update','--init','--recursive','--depth=1')
    return dest
def verify(data):
    if len(data)>1048576+48 or (len(data)-48)%4096 or data[48:].count(b'ATARISIO-W235'+bytes([0,7,23]))!=1 or data[:12]!=b'ATUP2350\x00\x07\x17\x01' or len(data)<=48 or len(data)-48!=struct.unpack_from('<I',data,12)[0] or hashlib.sha256(data[48:]).digest()!=data[16:48]:
        raise ValueError('Invalid package or version')
def finish(root,fw):
    run('cmake','--build',fw,'--target','atari_sio_updater')
    run(sys.executable,root/'PICO/tools/package_wifi.py',fw/'atari_sio_updater.bin',work/'ATARISIO.UPD')
    verify((work/'ATARISIO.UPD').read_bytes())
    run(sys.executable,root/'PICO/tools/build_term80.py',work)
    apps=[n+'.COM' for n in ('TERM80','SER80','TERM30','SER30','VGATEST','VGAALT')]
    for name in apps:
        if (work/name).read_bytes()!=(here/name).read_bytes():raise ValueError(name+' mismatch')
    out=work/'release'
    out.mkdir()
    for name in ('ATARISIO.UPD',*apps):shutil.copyfile(work/name,out/name)

if __name__=='__main__':
    root=clone('src','royedmund/Atari-XE-XEGS-BW-DOS','a62754d43e727957778088c3f2a385c5bc3a844a',False)
    fat=clone('src/fat','elehobica/pico_fatfs','417fca7fa519a915a7a697e3edf7b9a183243eaa')
    shutil.copytree(here/'firmware',root/'PICO/firmware',dirs_exist_ok=True)
    shutil.copyfile(here/'tools/build_term80.py',root/'PICO/tools/build_term80.py')
    sdk=clone('sdk','raspberrypi/pico-sdk','2.3.0')
    os.environ['PICO_SDK_PATH']=str(sdk)
    fw=work/'fw'
    flags='BUILD_UPDATER UPDATE_FLASH SD_PLAYER TRACKER FOUR_DRIVES PICOHD MIDIMON GAIA_STUDIO FILE_TRANSFER UPDATE_TBYB'
    run('cmake','-S',root/'PICO/firmware','-B',fw,'-G','Ninja','-DPICO_BOARD=pico2_w',
        '-DPICO_FATFS_PATH='+fat.as_posix(),'-DPICO_SDK_PATH='+sdk.as_posix(),
        '-DATARI_FW_MAJOR=0','-DATARI_FW_MINOR=7','-DATARI_FW_PATCH=23',
        '-DATARI_DISK_WRITE=ON','-DATARI_HD_EXPERIMENTAL_WRITE=ON','-DATARI_HD_ROLLBACK_TEST=OFF',
        '-DATARI_SMF_RAW_SYSEX=OFF',*['-DATARI_'+f+'=ON' for f in flags.split()])
    finish(root,fw)
