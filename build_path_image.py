"""Build a new PICOHD from a backup. Never edit the backup or a mounted card."""
from pathlib import Path
import json
import sys
import tempfile
from zipfile import ZipFile
import rebuild_2w
from build_bw_path import build, STARTUP
import picohd_v003 as hd


def generate(base, dest):
    if base.suffix.lower()=='.zip':
        with ZipFile(base) as z, tempfile.TemporaryDirectory(dir=dest.parent) as td:
            matches=[x for x in z.infolist() if Path(x.filename).name.upper()=='PICOHD.IMG']
            if len(matches)!=1 or matches[0].file_size!=67107216:
                raise ValueError('Expected exactly one full-size PICOHD.IMG in the backup ZIP')
            unpacked=Path(td)/'PICOHD.IMG'
            unpacked.write_bytes(z.read(matches[0]))
            return generate(unpacked,dest)
    original = base.read_bytes()
    before = hd.split(original)
    startup=b''.join(line.encode('ascii')+bytes([155]) for line in STARTUP)
    system=hd.volume(before[0],0)
    if hd.contents(system,[])['STARTUP.BAT'] not in (b'MAN HELP\x9b',b'MAN HELP\x9b'+startup,startup):
        raise ValueError('Preserve custom startup separately before migration')
    dest.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=dest) as work:
        # The general migration rejects conflicting .COMs. Recognise only
        # the legacy PCSYNC mirror and stage it separately in a scratch copy.
        source=base
        dev=hd.volume(before[1],1)
        alias=('TOOLS','PCSYNC.COM')
        old=hd.inventory(dev)
        if alias in old and old[alias] in (
                '044061f1b4439780d6fa017e74dec75e11f47f106c03d1b66e5403699a36c5b4',
                old.get(('COMMS','PCSYNC.COM'))):
            stage=before.copy()
            writer=hd.ImageWriter(dev)
            writer.retire(['TOOLS'],'PCSYNC.COM')
            stage[1]=hd.apply(stage[1],writer,1)
            source=Path(work)/'staged.img'
            source.write_bytes(hd.pack(stage))
        rebuild_2w.disks(dest,Path(work),source)
    target=dest/'SD/PICOHD.IMG'
    parts=hd.split(target.read_bytes())
    # TOOLS precedes COMMS. Keep any existing PCSYNC alias in step with
    # the current client so that a stale copy cannot mask the new one.
    dev=hd.volume(parts[1],1)
    expected=hd.inventory(dev)
    if alias in old:
        client=hd.contents(dev,['COMMS'])['PCSYNC.COM']
        if expected.get(alias)!=hd.sha(client):
            writer=hd.ImageWriter(dev)
            writer.add(['TOOLS'],'PCSYNC.COM',client,overwrite=True)
            parts[1]=hd.apply(parts[1],writer,1)
            expected[alias]=hd.sha(client)
            if hd.inventory(hd.volume(parts[1],1))!=expected:
                raise ValueError('Unexpected D2 alias changes')
            (dest/'D2/TOOLS/PCSYNC.COM').write_bytes(client)
            (dest/'partitions'/(hd.LABELS[1]+'.ATR')).write_bytes(parts[1])
    sysdisk=hd.volume(parts[0],0)
    files=hd.inventory(sysdisk)
    writer=hd.ImageWriter(sysdisk)
    driver=build()
    hd.xex(driver)
    for key,data in [(('DOS','PATH.SYS'),driver),(('STARTUP.BAT',),startup)]:
        if files.get(key)==hd.sha(data):
            continue
        if key==('DOS','PATH.SYS') and key in files:
            raise ValueError('Refusing to overwrite an unfamiliar PATH.SYS')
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
    if alias in expected:
        info['apps']['D2:>TOOLS>PCSYNC.COM']=dict(info['apps']['D2:>COMMS>PCSYNC.COM'],source='COMMS mirror')
    info.update(source=hd.sha(original),startup='\n'.join(STARTUP)+'\n',image_sha256=hd.sha(image),
                partitions=[hd.sha(p) for p in parts],driver_sha256=hd.sha(driver))
    meta.write_text(json.dumps(info,indent=2)+'\n')
    if target.read_bytes()!=image:
        raise IOError('Image readback failed')


if __name__=='__main__':
    generate(Path(sys.argv[1]),Path(sys.argv[2]))
