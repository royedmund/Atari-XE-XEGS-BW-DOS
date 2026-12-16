#!/usr/bin/env python3
"""Generate and regression-test all native GAIA XEX applications."""
import argparse
from pathlib import Path
import subprocess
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
    ('build_gaia_view.py',('--studio',), 'GAIASTUDIO.XEX'),
)

def run(script,*args):
    subprocess.run([sys.executable,str(script),*map(str,args)],cwd=ROOT,check=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'build-gaia-xex')
    args=parser.parse_args()
    out=args.output.resolve()
    for name in ('diag','view','edit','library','studio'):
        run(TESTS/f'test_gaia_{name}.py')
    out.mkdir(parents=True,exist_ok=True)
    for script,flags,name in APP_COMMANDS:
        run(TOOLS/script,*flags,out/name)

if __name__=='__main__':main()
