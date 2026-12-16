"""Build PCTERM.XEX: plain-text SIO RS232 transport commissioning client."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"transfer"))
from asm6502 import ASM,seg
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"tools"))
from pico_ui import console_title
BASE=0x4000
CIO=0xe456
SIO=0xe459
def build():
    a=ASM(BASE)
    def setb(p,v):a.i(0xa9,v);a.a(0x8d,p)
    def ptr(p,label):
        a.lo(0xa9,label);a.a(0x8d,p);a.lo(0xa9,label,True);a.a(0x8d,p+1)
    def call(s):a.a(0x20,s)
    def jmp(s):a.a(0x4c,s)
    def far(op,s):a.e(op^0x20,3);jmp(s)
    def control(op):
        a.i(0xa9,op);a.a(0x8d,"aux");a.i(0xa9,0x69);call("short_sio")
    a.e(0xd8);call("intro")
    # Only use a free IOCB; no closing an unrelated DOS file.
    a.a(0xad,0x350);a.i(0xc9,0xff);far(0xd0,"busy")
    ptr(0x354,"keyboard");setb(0x352,3);setb(0x35a,4);setb(0x35b,0)
    a.i(0xa2,0x10);call(CIO);a.a(0xad,0x353);a.i(0xc9,1);far(0xd0,"busy")
    control(0);far(0xb0,"unavailable")
    a.a(0xad,"reply",5);a.i(0xc9,0);far(0xd0,"unavailable")
    control(1);far(0xb0,"fault")
    a.a(0xad,"reply",5);a.i(0xc9,1);far(0xd0,"fault")
    call("ready")
    a.label("loop")
    a.a(0xad,0xd01f);a.i(0x29,2);far(0xf0,"exit")
    a.a(0xad,0x2fc);a.i(0xc9,0xff);a.r(0xf0,"poll")
    setb(0x352,7);setb(0x358,0);setb(0x359,0)
    a.i(0xa2,0x10);call(CIO)
    a.a(0x8d,"key");a.a(0xad,0x353);a.i(0xc9,1);far(0xd0,"fault")
    a.a(0xad,"key");a.i(0xc9,0x9b);a.r(0xd0,"not_return");a.i(0xa9,13);a.r(0xd0,"send")
    a.label("not_return");a.i(0xc9,0x7e);a.r(0xd0,"send");a.i(0xa9,8)
    a.label("send");a.a(0x8d,"aux");a.i(0xa9,0x6a);call("short_sio");far(0xb0,"fault")
    a.a(0xad,"reply",5);a.i(0xc9,1);far(0xd0,"fault")
    a.a(0xad,"reply",6);far(0xd0,"fault")
    a.label("poll")
    setb("aux",0);setb("cmd",0x6b);setb("length",68);call("sio");far(0xb0,"fault")
    for i,v in enumerate(b"T\x01"):
        a.a(0xad,"reply",i);a.i(0xc9,v);far(0xd0,"fault")
    a.a(0xad,"reply",3);far(0xd0,"fault")
    a.a(0xad,"reply",2);a.i(0xc9,65);far(0xb0,"fault")
    setb("index",0)
    a.label("display")
    a.a(0xad,"index");a.a(0xcd,"reply",2);far(0xf0,"loop")
    a.e(0xaa);a.a(0xbd,"reply",4);call("display_char")
    a.a(0xee,"index");jmp("display")
    # CR or bare LF becomes ATASCII EOL, CRLF becomes one EOL.
    a.label("display_char")
    a.a(0x8d,"char");a.i(0xc9,13);a.r(0xd0,"not_cr")
    setb("cr",1);a.i(0xa9,0x9b);jmp("put")
    a.label("not_cr");a.i(0xc9,10);a.r(0xd0,"ordinary")
    a.a(0xad,"cr");a.r(0xf0,"bare_lf");setb("cr",0);a.e(0x60)
    a.label("bare_lf");a.i(0xa9,0x9b);jmp("put")
    a.label("ordinary");setb("cr",0);a.a(0xad,"char")
    a.i(0xc9,32);a.r(0x90,"ignore");a.i(0xc9,127);a.r(0xb0,"ignore")
    a.label("put");a.a(0x8d,"char")
    setb(0x342,11);setb(0x348,0);setb(0x349,0)
    a.a(0xad,"char");a.i(0xa2,0);call(CIO)
    a.label("ignore");a.e(0x60)
    a.label("exit");control(3);far(0xb0,"uncertain")
    a.a(0xad,"reply",5);a.i(0xc9,2);far(0xd0,"uncertain")
    call("closed");jmp("cleanup")
    a.label("fault");control(3);call("lost");jmp("cleanup")
    a.label("uncertain");call("lost");jmp("cleanup")
    a.label("unavailable");call("noport");jmp("cleanup")
    a.label("busy");call("iobusy");a.e(0x60)
    a.label("cleanup");setb(0x352,12);a.i(0xa2,0x10);call(CIO);a.e(0x60)
    a.label("short_sio");a.a(0x8d,"cmd");setb("length",8);call("sio");a.r(0xb0,"bad")
    for i,v in enumerate(b"TRM!\x01"):
        a.a(0xad,"reply",i);a.i(0xc9,v);a.r(0xd0,"bad")
    a.e(0x18,0x60)
    a.label("sio")
    for p,v in [(0x300,0x6d),(0x301,1),(0x303,0x40),(0x306,1),(0x307,0),(0x309,0),(0x30b,0x54)]:setb(p,v)
    for p,s in [(0x302,"cmd"),(0x308,"length"),(0x30a,"aux")]:
        a.a(0xad,s);a.a(0x8d,p)
    ptr(0x304,"reply");call(SIO);a.e(0xd8);a.a(0xad,0x303);a.i(0xc9,1);a.r(0xd0,"bad")
    a.e(0x18,0x60)
    a.label("bad");a.e(0x38,0x60)
    messages={
        "intro":b"\x7d"+console_title("RS232 TERMINAL","0.1").encode()+b"\x9b9600 8N1 / PLAIN TEXT\x9b",
        "ready":b"READY - CONNECT HOST NOW.\x9bSELECT EXITS. LOCAL ECHO OFF.\x9b",
        "closed":b"\x9bCLOSED. DISCONNECT REMOTE HOST.\x9bRESTART PICO TO USE PC TRANSFER.\x9b",
        "lost":b"\x9bSERIAL ERROR OR DATA LOST.\x9bDISCONNECT HOST; RESTART PICO.\x9b",
        "noport":b"TERMINAL UNAVAILABLE OR BUSY.\x9bCHECK FIRMWARE / RESTART PICO.\x9b",
        "iobusy":b"KEYBOARD CHANNEL UNAVAILABLE.\x9bCLOSE FILES FIRST.\x9b",
    }
    for label,data in messages.items():
        a.label(label);ptr(0x344,label+"_data");setb(0x348,len(data));setb(0x349,0);setb(0x342,11)
        a.i(0xa2,0);call(CIO);a.e(0x60)
    for label,data in messages.items():a.label(label+"_data");a.e(*data)
    a.label("keyboard");a.e(75,58,0x9b)
    for label in ("key","aux","cmd","length","index","char","cr"):a.label(label);a.e(0)
    a.label("reply");a.e(*bytes(68))
    return b"\xff\xff"+seg(BASE,a.finish())+seg(0x2e0,bytes([0,0x40]))
if __name__=="__main__":
    out=Path(sys.argv[1] if len(sys.argv)>1 else "PCTERM.XEX")
    out.parent.mkdir(parents=True,exist_ok=True);data=build();out.write_bytes(data);print(out,len(data))

