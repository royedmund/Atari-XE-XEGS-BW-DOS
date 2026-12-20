"""Offline BW-DOS v003. Build a clean image or migrate a local backup into a new directory."""
import argparse
import json
from pathlib import Path
import struct
import tempfile

from bwdos_read import Volume, le
from bwdos_write import Writer, putle
from build_atari_suite import build, REBUILT, xex
from rebuild_picohd import (N, SIZE, ROOT, LABELS, MARK, STARTUP, offset, volume,
                            inventory, contents, apply, split, pack, sha)
from pc_download import safe_name

FOLDERS = ('MUSIC', 'COMMS', 'TOOLS')
MUSIC = ('MIDI', 'AXIOM', 'AXREC', 'AXSTUD', 'GAIA', 'PIANO', 'CHORD', 'SONG',
         'JUKEBOX', 'MULTI', 'RMT', 'SYNTH', 'SC55', 'RD6', 'FB01', 'EMT10')
COMMS = ('WIFI', 'FTP', 'NETTIME', 'PCSYNC', 'TELNET', 'IPCONFIG', 'PING', 'SSH')


def category(stem):
    if stem.startswith(MUSIC):
        return 'MUSIC'
    if stem.startswith(COMMS):
        return 'COMMS'
    return 'TOOLS'


def startup_v3(data):
    if any(c in data for c in (b'\x00', b'\r', b'\n')):
        raise ValueError('Expected ATASCII startup')
    if MARK in data:
        if not data.endswith(MARK + STARTUP) or data.count(MARK) != 1:
            raise ValueError('Check customised v002 startup before migration')
        data = data[:-len(MARK + STARTUP)]
    lines = data.split(b'\x9b')
    return b'\x9b'.join(line for line in lines if
        b' '.join(line.upper().split()).rstrip(b'>') not in
        (b'CD D2:>TOOLS', b'CHDIR D2:>TOOLS'))


class ImageWriter(Writer):
    """Directory operations restricted to the offline image overlay."""
    def mkdir(self, name, folder=()):
        parent = self.path(folder)
        maps, ds, buf = self.directory(parent)
        pos = self.find(buf, name)
        if pos is not None:
            self.path((*folder, name))
            return
        m, d = self.alloc(), self.alloc()
        header = bytearray(23)
        header[0] = 40
        header[6:17] = self.pack(name)
        putle(header, 1, parent)
        self.directory_save([m], [d], header)
        entry = bytearray(header)
        putle(entry, 1, m)
        putle(entry, 3, 0, 3)
        pos = next((i for i in range(23, len(buf), 23)
                    if not buf[i] or buf[i] & 16), len(buf))
        buf[pos:pos+23] = entry
        self.directory_save(maps, ds, buf)
        self.finish()

    def retire(self, folder, name):
        maps, ds, buf = self.directory(self.path(folder))
        pos = self.find(buf, name)
        if pos is None or buf[pos] & 33 or le(buf, pos+1) == le(self.boot, 40):
            raise ValueError('Cannot migrate protected entry ' + name)
        chain, blocks = self.chain(le(buf, pos+1), le(buf, pos+3, 3), True)
        buf[pos] = 16
        self.directory_save(maps, ds, buf)
        for n in chain + blocks:
            if n:
                self.mark(n, True)
        self.finish()


def blank(master, drive):
    raw = bytearray(SIZE)
    raw[:2] = b'\x96\x02'
    paras = (SIZE-16)//16
    struct.pack_into('<HHH', raw, 2, paras & 65535, 256, paras >> 16)
    raw[15] = int(drive == 0)
    raw[16:400] = master[16:400]
    boot = memoryview(raw)[16:144]
    struct.pack_into('<HHHBHHH', boot, 9, 36, N, N-37, 32, 4, 38, 38)
    boot[22:30] = LABELS[drive].encode().ljust(8)
    boot[30:32] = bytes(2)
    boot[39] = 81 + drive
    boot[40:42] = bytes(2)
    raw[offset(4):offset(36)] = bytes(4) + b'\x03' + b'\xff'*8187
    putle(raw, offset(36)+4, 37)
    pos = offset(37)
    raw[pos] = 40
    putle(raw, pos+3, 23, 3)
    raw[pos+6:pos+17] = Writer.pack('MAIN')
    return bytes(raw)


# Only retire the project's former binaries in managed D2 locations.
RETIRED = {'PCTERM','PCSTAT','ICE4800','ICE19200','ICET48','ICET022','ICET030',
           'ICET031','ICET100','ICETPICO'}


# Exact fingerprints from the retired VGA kit. Preserve unrelated commands
# with matching filenames and leave personal folders outside migration.
RETIRED_VGA = {
    '8c6b84b2b0713f86c01620ef3ab9704a6882b48ba41f30d7e8708673fafdeb59',
    'bf653b4ebb84c3650effdc432ad93079ebc052e76a79f4c7354d2ffc4b9a3c53',
    '813429ead9825d0dd1412b54433a68f93ca729a0d386ebaa676fd2bcaf116b89',
}


def fresh():
    masters = [(ROOT/'DISKS'/'upstream'/f'BW-DOS 1.5 Single Density {side}.atr').read_bytes()
               for side in 'AB']
    parts = [blank(masters[0], i) for i in range(4)]
    w = ImageWriter(volume(parts[0], 0))
    for name in ('DOS', 'MAN'):
        w.mkdir(name)
    expected = {}
    for data in masters:
        src = Volume(lambda n: data[16+(n-1)*128:16+n*128], 720, 128)
        for path, digest in inventory(src).items():
            if path in (('DOS','RS232.SYS'),('MAN','RS232.MAN')):
                continue
            if digest is None:
                continue
            if expected.get(path) == digest:
                continue
            if path in expected:
                raise ValueError('Duplicate master file')
            expected[path] = digest
            entry = next(e for e in src.resolve(path[:-1]) if e.name == path[-1])
            w.add(path[:-1], path[-1], b''.join(src.file(entry)))
    dos = Volume(w.sector, N, 256).resolve(['DOS'])
    putle(w.boot, 40, next(e.map for e in dos if e.name == 'XBW15.DOS'))
    w.finish()
    parts[0] = apply(parts[0], w, 0)
    check = inventory(volume(parts[0], 0))
    if {k:v for k,v in check.items() if v} != expected:
        raise ValueError('BW-DOS file mismatch')
    w = ImageWriter(volume(parts[3], 3))
    w.mkdir('TRANSFER')
    parts[3] = apply(parts[3], w, 3)
    return pack(parts)


def migrate(raw, tools, midipico=None):
    parts = split(raw)
    vols = [volume(p, i) for i,p in enumerate(parts)]
    for v in vols:
        Writer(v).validate()
    system, dev = vols[:2]
    sys_files = inventory(system)
    old = contents(system, [])['STARTUP.BAT']
    new = startup_v3(old)
    if old != new:
        w = Writer(system)
        w.add([], 'STARTUP.BAT', new, overwrite=True)
        parts[0] = apply(parts[0], w, 0)
        sys_files[('STARTUP.BAT',)] = sha(new)
    if inventory(volume(parts[0], 0)) != sys_files:
        raise ValueError('Unexpected system file change')
    expected = inventory(dev)
    apps = {}
    for filename in REBUILT:
        data = (tools/filename).read_bytes()
        xex(data)
        apps[filename[:-4]] = (data, 'suite')
    if midipico:
        data = midipico.read_bytes()
        xex(data)
        record = json.loads((ROOT/'DISKS/build-records/picohd-v002.json').read_text(encoding='utf8'))
        if sha(data) != record['tools']['MIDIPICO.XEX']['sha256']:
            raise ValueError('Expected v002 MIDIPICO')
        apps['MIDIPICO'] = (data, 'v002 MIDIPICO')
    w = ImageWriter(dev)
    for folder in FOLDERS:
        w.mkdir(folder)
        expected[(folder,)] = None
    for path in list(expected):
        name = path[-1]
        if (expected[path] is not None and path[:-1] in ((),('TOOLS',),('COMMS',))
                and name.endswith(('.COM','.XEX')) and (name[:-4] in RETIRED or expected[path] in RETIRED_VGA)):
            w.retire(path[:-1], name)
            del expected[path]
            continue
        if expected[path] is None or not name.endswith('.XEX'):
            continue
        stem = safe_name(name)[:-4]
        data = contents(dev, path[:-1])[name]
        xex(data)
        if stem in apps and apps[stem][1] != 'suite' and data != apps[stem][0]:
            raise ValueError('Conflicting legacy binaries: ' + name)
        apps.setdefault(stem, (data, '>'.join(path)))
        w.retire(path[:-1], name)
        del expected[path]
    # v002 cards may contain .COM copies alongside their original .XEX.
    # Retire only the verified identical copies outside the destination.
    for path in list(expected):
        if len(path) > 2 or not path[-1].endswith('.COM'):
            continue
        stem = path[-1][:-4]
        if stem not in apps or path[:-1] == (category(stem),):
            continue
        if path[:-1] and path[0] not in FOLDERS:
            continue
        sibling = contents(dev, path[:-1]).get(stem+'.XEX')
        if sibling is None or sha(sibling) != expected[path]:
            raise ValueError('Check conflicting command ' + '>'.join(path))
        w.retire(path[:-1], path[-1])
        del expected[path]
    installed = {}
    for stem,(data,source) in sorted(apps.items()):
        folder, name = category(stem), stem+'.COM'
        key = (folder, name)
        if key in expected and expected[key] != sha(data) and source != 'suite':
            raise ValueError('Existing command conflicts with '+name)
        if expected.get(key) != sha(data):
            w.add([folder], name, data, overwrite=key in expected)
        expected[key] = sha(data)
        installed['D2:>'+folder+'>'+name] = dict(source=source, bytes=len(data), sha256=sha(data))
    parts[1] = apply(parts[1], w, 1)
    if inventory(volume(parts[1], 1)) != expected:
        raise ValueError('D2 inventory or readback mismatch')
    out = pack(parts)
    if split(out) != parts or parts[2:] != split(raw)[2:]:
        raise ValueError('Partition verification failed')
    return out, dict(startup=new.decode('latin1').replace(chr(155),'\n'), apps=installed,
                     image_sha256=sha(out), partitions=[sha(p) for p in parts])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--base', type=Path, help='Offline backup of PICOHD.IMG')
    source.add_argument('--clean', action='store_true', help='Fresh D1-D4 with no personal files')
    parser.add_argument('--midipico', type=Path, help='Optional original v002 MIDIPICO binary')
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Choose a new output directory')
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as td:
        tmp = Path(td)
        build(tmp/'apps')
        raw = args.base.read_bytes() if args.base else fresh()
        out, info = migrate(raw, tmp/'apps', args.midipico)
        info['source'] = sha(raw) if args.base else 'Clean BW-DOS 1.5 A+B'
        stage = tmp/'candidate'
        stage.mkdir()
        target = stage/'PICOHD.IMG'
        target.write_bytes(out)
        (stage/'MANIFEST.json').write_text(json.dumps(info, indent=2)+'\n',encoding='utf8')
        if target.read_bytes()!=out or (args.base and sha(args.base.read_bytes())!=sha(raw)):
            raise ValueError('Disk readback or source changed')
        if args.output.exists():
            raise FileExistsError(args.output)
        stage.rename(args.output)
        print(len(info['apps']), 'commands verified', info['image_sha256'])


if __name__ == '__main__':
    main()
