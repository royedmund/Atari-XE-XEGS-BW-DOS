#!/usr/bin/env python3
"""Build the original-style Pico SIO MIDIMON using MADS; verify XEX layout."""
import argparse
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent

def verify(data):
    if data[:2] != b'\xff\xff':
        raise ValueError('Missing Atari XEX header')
    pos = 2
    run = None
    font = False
    display = False
    code = False
    while pos < len(data):
        if data[pos:pos+2] == b'\xff\xff':
            pos += 2
            continue
        if pos + 4 > len(data):
            raise ValueError('Truncated segment header')
        start, end = struct.unpack_from('<HH', data, pos)
        pos += 4
        if end < start or pos + end - start + 1 > len(data):
            raise ValueError('Invalid/truncated segment')
        chunk = data[pos:pos+end-start+1]
        pos += len(chunk)
        if start == 0x02e0 and end == 0x02e1:
            if run is not None:
                raise ValueError('Multiple RUNAD segments')
            run = int.from_bytes(chunk, 'little')
        elif start == 0x3800 and end < 0x3c00:
            display = True
        elif start == 0x3c00 and end == 0x3fff:
            font = chunk == (HERE / 'font.fnt').read_bytes()
        elif 0x4000 <= start <= end < 0x8000:
            code |= start == 0x4000
        else:
            raise ValueError(f'Unexpected segment {start:04X}-{end:04X}')
    if not (run == 0x4000 and font and display and code):
        raise ValueError('Missing RUNAD, display list, original font or code')
    return len(data)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', nargs='?', type=Path, default=Path('MIDISIO.XEX'))
    p.add_argument('--mads', default='mads', help='MADS executable path')
    args = p.parse_args()
    exe = shutil.which(args.mads)
    if not exe:
        p.error('MADS not found; install it or provide --mads PATH')
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / 'MIDISIO.XEX'
        subprocess.run([str(Path(exe).resolve()), 'main.s', '-o:' + str(out)],
                       cwd=HERE, check=True)
        data = out.read_bytes()
        size = verify(data)
        args.output.write_bytes(data)
    print(f'{args.output}: {size} bytes, XEX layout verified')

if __name__ == '__main__':
    main()
