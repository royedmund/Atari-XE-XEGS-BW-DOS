#!/usr/bin/env python3
"""Generate and regression-test all native GAIA XEX applications."""
import argparse
from pathlib import Path
import subprocess
import struct
import sys

ROOT=Path(__file__).resolve().parents[2]
TOOLS=ROOT/'PICO'/'tools'
TESTS=ROOT/'PICO'/'tests'
APP_COMMANDS=(
    ('build_gaia_diag.py',(), 'GAIADIAG.XEX'),
    ('build_gaia_diag.py',('--dump',), 'GAIADUMP.XEX'),
    ('build_gaia_view.py',(), 'GAIAVIEW.XEX'),
    ('build_gaia_view.py',('--edit',), 'GAIAEDIT.XEX'),
    ('build_gaia_view.py',('--library',), 'GAIALIB.XEX'),
    ('build_gaia_view.py',('--studio',), 'GAIASTUD.XEX'),
)

def run(script,*args):
    subprocess.run([sys.executable,str(script),*map(str,args)],cwd=ROOT,check=True)

def validate_xex(path):
    if len(path.stem)>8 or path.suffix.upper()!='.XEX':
        raise ValueError(f'Not a BW-DOS 8.3 executable: {path.name}')
    data=path.read_bytes()
    if data[:2]!=b'\xff\xff':
        raise ValueError(f'Invalid XEX header: {path}')
    pos=2
    while pos<len(data):
        start,end=struct.unpack_from('<HH',data,pos)
        if not start<=end<0xa000:
            raise ValueError(f'Unsafe XEX segment {start:#x}..{end:#x}: {path}')
        pos+=4+end-start+1
    if pos!=len(data):
        raise ValueError(f'Truncated XEX segment: {path}')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'build-gaia-xex')
    args=parser.parse_args()
    out=args.output.resolve()
    run(TOOLS/'midi_profiles.py','--check')
    for name in ('diag','view','edit','library','studio'):
        run(TESTS/f'test_gaia_{name}.py')
    out.mkdir(parents=True,exist_ok=True)
    for script,flags,name in APP_COMMANDS:
        run(TOOLS/script,*flags,out/name)
        validate_xex(out/name)

if __name__=='__main__':main()
