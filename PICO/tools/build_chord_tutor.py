#!/usr/bin/env python3
"""CHORDTUT V0.3: beginner triads using SONGTUT's tested renderer and transport."""
import argparse,struct
from pathlib import Path

# Same C3-B3 octave. Inversions avoid crossing into another octave.
CHORDS=(
    ("C MAJOR",(48,52,55),(1,3,5)),
    ("D MINOR",(50,53,57),(1,3,5)),
    ("E MINOR",(52,55,59),(1,3,5)),
    ("F MAJOR (2ND INV)",(48,53,57),(1,2,5)),
    ("G MAJOR (2ND INV)",(50,55,59),(1,2,5)),
    ("A MINOR (1ST INV)",(48,52,57),(1,2,5)),
)
def group(letter,name,ids):
    return (letter,name,tuple((str(i),(3,),"") for i in ids))
GROUPS=(
    group("A","MAJOR CHORDS",(0,3,4)),
    group("B","MINOR CHORDS",(1,2,5)),
    group("C","C - G - AM - F",(0,4,5,3)),
)
CHORD_PHRASES=[(si,pi,*p) for si,(_,_,ps) in enumerate(GROUPS) for pi,p in enumerate(ps)]
CHORD_STARTS=tuple(next(i for i,p in enumerate(CHORD_PHRASES) if p[0]==si) for si in range(len(GROUPS)))
def chord_timeline():
    groups=[s[2] for s in GROUPS]+[(p[2:],) for p in CHORD_PHRASES]
    starts=[];ends=[];ids=[];times=[]
    for group in groups:
        starts.append(len(ids));ticks=0
        for notes,beats,_ in group:
            for n,b in zip(notes,beats):
                ids.append(int(n));ticks+=96*b
                times.append(ticks*666667//96000)
        ends.append(len(ids))
    return starts,ends,ids,times
def midi(phrases):
    def vlq(n):
        b=[n&127];n>>=7
        while n:b.insert(0,(n&127)|128);n>>=7
        return bytes(b)
    track=bytearray(b"\x00\xff\x51\x03\x0a\x2c\x2b\x00\xc0\x00")
    gap=0
    for notes,beats,_ in phrases:
        for cid,b in zip(notes,beats):
            pitches=CHORDS[int(cid)][1];hold=b*96-24
            for j,n in enumerate(pitches):track+=vlq(gap if j==0 else 0)+bytes((0x90,n,80))
            for j,n in enumerate(pitches):track+=vlq(hold if j==0 else 0)+bytes((0x80,n,0))
            gap=24
    track+=vlq(gap)+b"\xff\x2f\x00"
    return b"MThd"+struct.pack(">IHHH",6,0,1,96)+b"MTrk"+struct.pack(">I",len(track))+track
def demo_files():
    out={}
    for letter,_,ps in GROUPS:
        out[f"CHD{letter}00.MID"]=midi(ps)
        for i,p in enumerate(ps,1):out[f"CHD{letter}{i:02}.MID"]=midi((p,))
    return out
def build():
    from build_song_tutor import build as shared_build
    return shared_build(chord_mode=True)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path,nargs="?",default=Path("CHORDTUT.XEX"))
    p.add_argument("--demos",type=Path)
    args=p.parse_args();data,_=build();args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_bytes(data)
    print(args.output,len(data),"bytes")
    if args.demos:
        args.demos.mkdir(parents=True,exist_ok=True)
        for name,data in demo_files().items():(args.demos/name).write_bytes(data)
        print(len(demo_files()),"demonstrations",args.demos)
