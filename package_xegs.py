"""Build a clean dual-screen installation from repository masters, offline."""
from pathlib import Path
from datetime import datetime
from unittest.mock import patch
import json
import shutil
import tempfile
import sys
import rebuild_2w as builder
from rebuild_2w import hd, put
from build_path_image import generate

def build(dest, gfx=False, media=False):
    dest.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        stage = work/'stage'
        master = work/'master.img'
        put(master, hd.fresh())
        generate(master,stage)
        parts = hd.split((stage/'SD/PICOHD.IMG').read_bytes())
        before = parts.copy()
        dev = hd.volume(parts[1],1)
        expected = hd.inventory(dev)
        writer = hd.ImageWriter(dev)
        vga = hd.ROOT/'PICO/experimental/VGA'
        files = sorted((vga/'clients').glob('*.COM'))
        if {src.stem for src in files} != {
            'TERM80','TERM30','ANSI80','VGA8',
            'VGATEST','VGAALT','VGA8DIAG','VGAPLAY','VGAMUSIC','VGASAA','VGAGAIA','VGAMULTI'
        }:
            raise ValueError('Check VGA client inventory')
        examples = [hd.ROOT/'PICO/atari/demos/mandelbrot'/n for n in ('MANDEL.COM','MANDEL.LST')] if gfx else []
        if media:
            suite = sorted((hd.ROOT/'PICO/atari/media').glob('*.COM'))
            if {src.stem for src in suite} != {'MIDISYN','MIDIDRUM','MIDISONG','MIDISFX','NETTERM'}:
                raise ValueError('Check media client inventory')
            files += suite
        for src in files+[hd.ROOT/'PICO/sdk/PICOBUS.LST']+examples:
            folder = 'TOOLS' if src in examples or src.suffix=='.LST' else 'MUSIC' if src.stem in ('VGASAA','VGAGAIA','VGAMULTI','VGAMUSIC','VGAPLAY','MIDISYN','MIDIDRUM','MIDISONG','MIDISFX') else 'COMMS'
            data = src.read_bytes()
            if src.suffix=='.COM':
                hd.xex(data)
            writer.add([folder],src.name,data)
            expected[folder,src.name] = hd.sha(data)
        parts[1] = hd.apply(parts[1],writer,1)
        image = hd.pack(parts)
        target = dest/'PICOHD.IMG'
        put(target,image)
        check = hd.split(target.read_bytes())
        if len(image)!=67107216 or check!=parts or check[0]!=before[0] or check[2:]!=before[2:]:
            raise ValueError('Image changed outside D2 or invalid geometry')
        for i,part in enumerate(check):
            hd.Writer(hd.volume(part,i)).validate()
        if hd.inventory(hd.volume(check[1],1))!=expected:
            raise ValueError('D2 readback mismatch')
        startup = hd.contents(hd.volume(check[0],0),[])['STARTUP.BAT']
        if startup != (b'PATH.SYS D1:>DOS;D2:>TOOLS;D2:>MUSIC;D2:>COMMS\x9b'
                       b'CLOCK.SYS ON\x9bTIMESYNC\x9bDARK\x9b'):
            raise ValueError('Unexpected STARTUP.BAT')
        manifest = {'startup':startup[:-1].decode('latin1').split('\x9b'),'image_sha256':hd.sha(image),'partitions':dict(zip(hd.LABELS,map(hd.sha,check))),
                    'D2':{'>'.join(k):v for k,v in sorted(expected.items()) if v}}
        put(dest/'MANIFEST.json',(json.dumps(manifest,indent=2)+'\n').encode())
        for folder in ('MIDI','TUTOR'):
            shutil.copytree(stage/'SD'/folder,dest/'extras'/folder)
        for name in ('FIRST.MID','DRUMS.MID'):
            put(dest/'extras/MIDI'/name,(vga/name).read_bytes())
        shutil.copyfile(stage/'SD/WIFI.CFG.example',dest/'extras/WIFI.CFG.example')
        shutil.make_archive(str(dest/'SD-Extras'),'zip',dest/'extras')
        shutil.rmtree(dest/'extras')
        print('Validated',len(manifest['D2']),'D2 files, SHA256',hd.sha(image))

if __name__=='__main__':
    # Freeze FAT-style directory timestamps only in this release process.
    # Normal File Manager edits retain their actual creation time.
    with patch('bwdos_write.datetime') as clock:
        clock.now.return_value = datetime(2026,12,20)
        build(Path(sys.argv[1]).resolve(),gfx="--gfx" in sys.argv[2:],media="--media" in sys.argv[2:])
