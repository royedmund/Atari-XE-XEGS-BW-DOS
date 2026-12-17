#!/usr/bin/env python3
"""Read-only diagnosis matching the Pico V0.7.12 JUKEBOX SMF validation rules."""
import argparse
from pathlib import Path

MAX_SIZE=0xffffffff
MAX_TRACKS=128
MAX_US=1200000000

def allowed(p):
    n=len(p)
    if n<2 or n>1024 or p[-1]!=0xf7 or any(b&128 for b in p[:-1]):return False
    if n==5 and p[0]==0x7e and p[2]==9 and 1<=p[3]<=3:return True
    if 10<=n<=256 and p[0]==0x41 and p[2:4]==b"\x42\x12" and p[4] in (0x40,0x41):
        return sum(p[4:-1])%128==0 and n-9<=16384-((p[5]<<7)|p[6])
    return False

def check(data,legacy=False,axiom=False):
    """Return (Pico error code, reason); zero means supported by the parser."""
    old=legacy or axiom
    if not 0<len(data)<=MAX_SIZE:return 2,"Empty or outside FAT32 size range"
    if old and len(data)>65536:return 2,"Larger than 64 KiB"
    limit=32 if old else MAX_TRACKS
    def u(p,n):return int.from_bytes(data[p:p+n],"big")
    if len(data)<14 or data[:4]!=b"MThd":return 3,"Missing or truncated MThd header"
    h=u(4,4)
    if h<6 or h>len(data)-8:return 3,"Invalid header length"
    fmt,n,div=u(8,2),u(10,2),u(12,2)
    if fmt>(1 if old else 2):return 3,f"Unsupported SMF format {fmt}"
    if not n or n>limit:return 3,f"Unsupported track count {n} (maximum {limit})"
    if fmt==0 and n!=1:return 3,"Format 0 requires exactly one track"
    fixed=0
    if div&0x8000:
        fps=256-(div>>8)
        if old or fps not in (24,25,29,30) or not div&255:return 3,"Unsupported SMPTE timing"
        fixed=1001000000 if fps==29 else 1000000
        div=(30000 if fps==29 else fps)*(div&255)
    if not div:return 3,"Zero PPQN division"
    class Bad(ValueError):pass
    class Track:
        def __init__(self,i,p,end):
            self.i=i;self.p=p;self.end=end;self.tick=0;self.running=0;self.live=True;self.sysex_open=False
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
            if old and self.tick+d>0xffffffff:self.fail("Tick overflow")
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
        last=0;tempo=500000;rem=0;total=0;forward=0;skip=0;events=0
        while True:
            t=min((t for t in tracks if t.live),key=lambda t:t.i if fmt==2 else t.tick,default=None)
            if t is None:
                if axiom and not events:return 3,"AXIOM requires at least one channel event"
                return 0,f"Supported SMF format {fmt}, {n} track(s), {total/1000000:.1f} s"+(f"; SysEx: {forward} forwarded, {skip} skipped event(s)" if forward or skip else "")
            us,rem=divmod((t.tick-last)*(fixed or tempo)+rem,div);last=t.tick;total+=us
            if total>0xffffffffffffffff:t.fail("Duration overflow")
            if old and total>MAX_US:t.fail("Song exceeds 20-minute duration limit")
            if axiom and total>600000000:t.fail("AXIOM take exceeds 10-minute duration limit")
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
                    if length or t.p!=t.end or t.sysex_open:t.fail("Invalid end-of-track, extra data or unclosed SysEx")
                    t.live=False
                    if fmt==2:last=0;tempo=500000
                    continue
                if kind==0x51:
                    if length!=3:t.fail("Invalid tempo length")
                    tempo=u(t.p,3)
                    if not tempo:t.fail("Zero tempo")
                t.p+=length
            elif status in (0xf0,0xf7):
                if legacy:t.fail("SysEx event not supported by V0.5.7 player")
                length=t.vlq()
                if length>t.end-t.p:t.fail("Truncated SysEx event")
                payload=data[t.p:t.p+length];t.p+=length
                if status==0xf0 or t.sysex_open:
                    if status==0xf0 and t.sysex_open:t.fail("Nested SysEx start")
                    complete=bool(payload) and payload[-1]==0xf7
                    if any(b&128 for b in (payload[:-1] if complete else payload)):t.fail("Invalid SysEx data byte")
                    if status==0xf0 and complete and not axiom and allowed(payload):forward+=1
                    else:skip+=1
                    t.sysex_open=not complete
                else:skip+=1
            elif 0x80<=status<0xf0:
                if t.sysex_open:t.fail("Channel event inside split SysEx")
                count=1 if (status&0xe0)==0xc0 else 2
                for _ in range(count):
                    if t.byte()&128:t.fail("Invalid channel data byte")
                events+=1
                if axiom and events>4096:t.fail("AXIOM take exceeds 4096 channel events")
            else:t.fail(f"Unsupported MIDI status 0x{status:02X}")
            t.next()
    except Bad as e:return 3,str(e)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("path",type=Path,help="MIDI file or folder")
    modes=p.add_mutually_exclusive_group()
    modes.add_argument("--legacy",action="store_true",help="Check against V0.5.7 instead")
    modes.add_argument("--axiom",action="store_true",help="Check V0.5.9 AXIOM Studio channel-only import limits")
    a=p.parse_args()
    files=sorted((f for f in a.path.iterdir() if f.is_file() and f.suffix.lower()==".mid"),key=lambda f:f.name.lower()) if a.path.is_dir() else [a.path]
    if not files:p.error("No .MID files found")
    failed=0
    for f in files:
        try:
            if f.stat().st_size>MAX_SIZE:code,reason=2,"Outside FAT32 size range"
            else:code,reason=check(f.read_bytes(),a.legacy,a.axiom)
        except OSError as e:code,reason=1,str(e)
        failed+=bool(code)
        print(f"{f.name}: {'OK' if not code else 'ERROR %02d'%code} - {reason}")
    print(f"{len(files)-failed}/{len(files)} supported; {failed} rejected")
    return int(bool(failed))
if __name__=="__main__":raise SystemExit(main())
