"""Build a new PICOHD from a backup. Never edit the backup or a mounted card."""
from pathlib import Path
import json
import sys
import tempfile
import rebuild_2w
from build_bw_path import build, STARTUP
import picohd_v003 as hd


def generate(base, dest):
    original = base.read_bytes()
    before = hd.split(original)
    if (hd.contents(hd.volume(before[0],0),[])['STARTUP.BAT'] != b'MAN HELP\x9b'):
        raise ValueError('Preserve custom startup separately before migration')
    dest.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=dest) as work:
        rebuild_2w.disks(dest,Path(work),base)
    target=dest/'SD/PICOHD.IMG'
    parts=hd.split(target.read_bytes())
    sysdisk=hd.volume(parts[0],0)
    files=hd.inventory(sysdisk)
    writer=hd.ImageWriter(sysdisk)
    startup=bytes([155]).join(line.encode('ascii') for line in STARTUP)+bytes([155])
    driver=build()
    hd.xex(driver)
    for key,data in [(('DOS','PATH.SYS'),driver),(('STARTUP.BAT',),startup)]:
        writer.add(list(key[:-1]),key[-1],data,overwrite=key==('STARTUP.BAT',))
        files[key]=hd.sha(data)
    parts[0]=hd.apply(parts[0],writer,0)
    if hd.inventory(hd.volume(parts[0],0))!=files:
        raise ValueError('Unexpected D1 changes')
    image=hd.pack(parts)
    if hd.split(image)!=parts or parts[2:]!=before[2:] or base.read_bytes()!=original:
        raise ValueError('Image verification failed')
    target.write_bytes(image)
    (dest/'partitions'/(hd.LABELS[0]+'.ATR')).write_bytes(parts[0])
    (dest/'STARTUP.BAT').write_bytes(startup)
    (dest/'PATH.SYS').write_bytes(driver)
    meta=dest/'MANIFEST.json'
    info=json.loads(meta.read_text())
    info.update(startup='\n'.join(STARTUP)+'\n',image_sha256=hd.sha(image),
                partitions=[hd.sha(p) for p in parts],driver_sha256=hd.sha(driver))
    meta.write_text(json.dumps(info,indent=2)+'\n')
    if target.read_bytes()!=image:
        raise IOError('Image readback failed')


if __name__=='__main__':
    generate(Path(sys.argv[1]),Path(sys.argv[2]))
