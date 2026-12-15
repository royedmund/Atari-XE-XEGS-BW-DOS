#!/usr/bin/env python3
"""Read-only diagnosis matching the Pico V0.5.7 SMF player's validation rules."""
import argparse
from pathlib import Path

MAX_SIZE=65536
MAX_TRACKS=32
MAX_US=1200000000

def check(data):
    """Return (Pico error code, reason); zero means supported by the parser."""
    if not 0<len(data)<=MAX_SIZE:return 2,"Empty or larger than 64 KiB"
    def u(p,n):return int.from_bytes(data[p:p+n],"big")
    if len(data)<14 or data[:4]!=b"MThd":return 3,"Missing or truncated MThd header"
    h=u(4,4)
    if h<6 or h>len(data)-8:return 3,"Invalid header length"
    fmt,n,div=u(8,2),u(10,2),u(12,2)
    if fmt>1:return 3,f"Unsupported SMF format {fmt}"
    if not n or n>MAX_TRACKS:return 3,f"Unsupported track count {n} (maximum 32)"
    if fmt==0 and n!=1:return 3,"Format 0 requires exactly one track"
    if div&0x8000:return 3,"SMPTE timing not supported"
    if not div:return 3,"Zero PPQN division"
    class Bad(ValueError):pass
    class Track:
        def __init__(self,i,p,end):
            self.i=i;self.p=p;self.end=end;self.tick=0;self.running=0;self.live=True
        def fail(self,msg):raise Bad(f"Track {self.i+1}, offset 0x{self.p:X}: {msg}")
        def byte(self):
            if self.p>=self.end:self.fail("Truncated event")
            b=data[self.p];self.p+=1;return b
        def vlq(self):
            v=0
            for _ in range(4):
                b=self.byte();v=(v<<7)|(b&127)
                if not b&128:return v
            self.fail("Invalid variable-length quantity")
        def next(self):
            d=self.vlq()
            if self.tick+d>0xffffffff:self.fail("Tick overflow")
            self.tick+=d
            if self.p>=self.end:self.fail("Missing event or end-of-track")
    try:
        p=8+h;tracks=[]
        for i in range(n):
            if len(data)-p<8 or data[p:p+4]!=b"MTrk":raise Bad(f"Missing MTrk chunk {i+1}")
            length=u(p+4,4);p+=8
            if not length or length>len(data)-p:raise Bad(f"Invalid length of track {i+1}")
            t=Track(i,p,p+length);t.next();tracks.append(t);p+=length
        if p!=len(data):raise Bad("Trailing bytes after declared tracks")
        last=0;tempo=500000;rem=0;total=0
        while True:
            t=min((t for t in tracks if t.live),key=lambda t:t.tick,default=None)
            if t is None:return 0,f"Supported SMF format {fmt}, {n} track(s), {total/1000000:.1f} s"
            us,rem=divmod((t.tick-last)*tempo+rem,div);last=t.tick;total+=us
            if total>MAX_US:t.fail("Song exceeds 20-minute duration limit")
            if t.p>=t.end:t.fail("Missing event")
            status=data[t.p]
            if status&128:
                t.p+=1;t.running=status if status<0xf0 else 0
            else:
                status=t.running
                if not status:t.fail("Invalid running status")
            if status==0xff:
                kind=t.byte();length=t.vlq()
                if length>t.end-t.p:t.fail("Truncated meta event")
                if kind==0x2f:
                    if length or t.p!=t.end:t.fail("Invalid end-of-track or extra data after it")
                    t.live=False;continue
                if kind==0x51:
                    if length!=3:t.fail("Invalid tempo length")
                    tempo=u(t.p,3)
                    if not tempo:t.fail("Zero tempo")
                t.p+=length
            elif status in (0xf0,0xf7):t.fail("SysEx event not supported by current Pico player")
            elif 0x80<=status<0xf0:
                count=1 if (status&0xe0)==0xc0 else 2
                for _ in range(count):
                    if t.byte()&128:t.fail("Invalid channel data byte")
            else:t.fail(f"Unsupported MIDI status 0x{status:02X}")
            t.next()
    except Bad as e:return 3,str(e)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("path",type=Path,help="MIDI file or folder")
    a=p.parse_args()
    files=sorted((f for f in a.path.iterdir() if f.is_file() and f.suffix.lower()==".mid"),key=lambda f:f.name.lower()) if a.path.is_dir() else [a.path]
    if not files:p.error("No .MID files found")
    failed=0
    for f in files:
        try:
            if f.stat().st_size>MAX_SIZE:code,reason=2,"Larger than 64 KiB"
            else:code,reason=check(f.read_bytes())
        except OSError as e:code,reason=1,str(e)
        failed+=bool(code)
        print(f"{f.name}: {'OK' if not code else 'ERROR %02d'%code} - {reason}")
    print(f"{len(files)-failed}/{len(files)} supported; {failed} rejected")
    return int(bool(failed))
if __name__=="__main__":raise SystemExit(main())
