"""Build the PICO UI serial diagnostic for PCSTAT.COM and the tracked PCSTAT.XEX fixture."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"transfer"))
from asm6502 import ASM,seg
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"tools"))
from pico_ui import console_title
BASE=0x4000
def build():
    a=ASM(BASE)
    def setb(p,v):a.i(0xa9,v);a.a(0x8d,p)
    def ptr(p,label):
        a.lo(0xa9,label);a.a(0x8d,p);a.lo(0xa9,label,True);a.a(0x8d,p+1)
    def print_msg(label,n):
        ptr(0x344,label);setb(0x348,n);setb(0x349,0);setb(0x342,11)
        a.i(0xa2,0);a.a(0x20,0xe456)
    a.e(0xd8)
    for p,v in [(0x300,0x6d),(0x301,1),(0x302,0x66),(0x303,0x40),(0x306,2),(0x307,0),(0x308,8),(0x309,0),(0x30a,0),(0x30b,0)]:setb(p,v)
    ptr(0x304,"reply");a.a(0x20,0xe459);a.e(0xd8)
    a.a(0xad,0x303);a.i(0xc9,1);a.r(0xd0,"bad")
    for i,v in enumerate(b"PCS!\x02"):
        a.a(0xad,"reply",i);a.i(0xc9,v);a.r(0xd0,"bad")
    title=console_title("PC STATUS","1.0").encode()+b"\x9b"
    good=title+b"PICOSIO PC SERIAL V2 ENABLED\x9bUSE IMPORT2 TO RECEIVE FILES\x9b"
    bad=title+b"PC SERIAL V2 NOT AVAILABLE\x9bCHECK PICO FIRMWARE\x9b"
    print_msg("good",len(good));a.e(0x60)
    a.label("bad");print_msg("badmsg",len(bad));a.e(0x60)
    a.label("reply");a.e(*bytes(8))
    a.label("good");a.e(*good)
    a.label("badmsg");a.e(*bad)
    return b"\xff\xff"+seg(BASE,a.finish())+seg(0x2e0,bytes([0,0x40]))
if __name__=="__main__":
    out=Path(sys.argv[1] if len(sys.argv)>1 else "PCSTAT.XEX")
    out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(build());print(out,len(build()))

