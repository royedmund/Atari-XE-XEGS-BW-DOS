"""Build the RAM-resident PCSYNC.XEX commissioning utility."""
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
    def msg(label):a.a(0x20,label)
    def jmp(label):a.a(0x4c,label)
    def far(branch,label):
        a.e(branch^0x20,3);jmp(label)
    def cmd(op):a.i(0xa9,op);a.a(0x20,"sio")
    a.e(0xd8)
    msg("intro")
    cmd(0);far(0xb0,"unsupported")
    for state in (0,1,5):
        a.i(0xc9,state);a.r(0xf0,"arm")
    jmp("halt")
    a.label("arm")
    cmd(1);far(0xb0,"halt")
    a.i(0xc9,1);far(0xd0,"halt")
    msg("ready")
    a.label("loop")
    a.a(0x20,"delay")
    cmd(0);far(0xb0,"loop")
    a.i(0xc9,4);far(0xf0,"release")
    a.i(0xc9,5);far(0xf0,"release")
    a.i(0xc9,6);far(0xf0,"halt")
    a.i(0xc9,0);far(0xf0,"halt")
    a.i(0xc9,1);a.r(0xd0,"loop")
    a.a(0xad,0xd01f);a.i(0x29,2);a.r(0xd0,"loop")
    cmd(2);a.r(0xb0,"loop")
    a.i(0xc9,0);a.r(0xd0,"loop")
    msg("cancelled");a.e(0x60)
    a.label("release")
    cmd(3);far(0xb0,"loop")
    a.i(0xc9,5);far(0xd0,"loop")
    a.a(0x4c,0xe477)
    a.label("unsupported")
    msg("oldfw");a.e(0x60)
    a.label("halt")
    msg("fault")
    a.label("stop");jmp("stop")
    a.label("delay")
    a.a(0xad,0x14);a.a(0x8d,"tick")
    a.label("wait");a.a(0xad,0x14);a.e(0x38);a.a(0xed,"tick");a.i(0xc9,50);a.r(0x90,"wait");a.e(0x60)
    a.label("sio")
    a.a(0x8d,"op")
    for p,v in [(0x300,0x6d),(0x301,1),(0x302,0x68),(0x303,0x40),(0x306,2),(0x307,0),(0x308,8),(0x309,0),(0x30b,0x53)]:setb(p,v)
    a.a(0xad,"op");a.a(0x8d,0x30a)
    ptr(0x304,"reply")
    a.a(0x20,0xe459);a.e(0xd8)
    a.a(0xad,0x303);a.i(0xc9,1);a.r(0xd0,"sio_fail")
    for i,v in enumerate(b"SYN!\x01"):
        a.a(0xad,"reply",i);a.i(0xc9,v);a.r(0xd0,"sio_fail")
    a.a(0xad,"reply",5);a.e(0x18,0x60)
    a.label("sio_fail");a.e(0x38,0x60)
    messages={
        "intro":console_title("PC SYNC","1.0").encode()+b"\x9bCLOSE ALL FILES BEFORE USE.\x9b",
        "ready":b"READY - USE WINDOWS FILE MANAGER.\x9bSELECT TO CANCEL BEFORE INSTALL.\x9bDO NOT RESET DURING INSTALL.\x9b",
        "cancelled":b"MAINTENANCE CANCELLED.\x9b",
        "oldfw":b"PCSYNC NOT AVAILABLE - CHECK FW.\x9b",
        "fault":b"STOP - DO NOT ACCESS DISKS.\x9bCHECK WINDOWS STATUS / RECOVERY.\x9b",
    }
    for label,data in messages.items():
        a.label(label);ptr(0x344,label+"_data");setb(0x348,len(data));setb(0x349,0);setb(0x342,11)
        a.i(0xa2,0);a.a(0x20,0xe456);a.e(0x60)
    for label,data in messages.items():a.label(label+"_data");a.e(*data)
    a.label("op");a.e(0)
    a.label("tick");a.e(0)
    a.label("reply");a.e(*bytes(8))
    return b"\xff\xff"+seg(BASE,a.finish())+seg(0x2e0,bytes([0,0x40]))
if __name__=="__main__":
    out=Path(sys.argv[1] if len(sys.argv)>1 else "PCSYNC.XEX")
    out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(build());print(out,len(build()))

