"""Instruction-level tests for PIANOTUT (mock SIO/VBI; not ANTIC or USB)."""
import sys,struct
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from py65.devices.mpu6502 import MPU
from build_piano_tutor import build,lesson_screens,demo_midi,note_name,SCREEN,CH,RTC,HELD,FONT
from check_midi import check
class Machine:
    def __init__(self):
        self.cpu=MPU();self.m=self.cpu.memory;data,self.labels=build()
        p=2
        while p<len(data):
            lo,hi=struct.unpack_from("<HH",data,p);p+=4
            n=hi-lo+1;self.m[lo:hi+1]=data[p:p+n];p+=n
        self.cpu.pc=self.labels["start"]
        self.m[0x22f]=0x22;self.m[0x2f4]=0xe0
        self.events=[];self.state=0;self.ops=[];self.dropped=0;self.failed=False
    def get(self,k):return self.m[self.labels[k]]
    def line(self,row):return "".join(chr((x&127)+32) for x in self.m[SCREEN+row*40:SCREEN+(row+1)*40])
    def sio(self):
        m=self.m;cmd=m[0x302];aux=m[0x30a];op=m[0x30b];dst=m[0x304]|m[0x305]<<8
        n=m[0x308]|m[0x309]<<8;self.ops.append((cmd,aux,op))
        m[0x303]=1
        if cmd==0x52:
            assert n==64 and op==0
            if self.failed and aux==4:m[0x303]=139;return
            r=bytearray(64);r[:6]=b"RXM!\x01\x29"
            struct.pack_into("<I",r,8,self.dropped)
            if aux==4:
                events,self.events=self.events[:6],self.events[6:]
                r[6]=len(events);r[7]=len(self.events)
                for i,e in enumerate(events):r[16+8*i:24+8*i]=struct.pack("<I",i)+bytes(e)
            if aux==2:self.state=0
        elif cmd==0x59:
            assert n==16 and op==1
            if aux in (1,2,6):self.state={1:2,2:3,6:1}[aux]
            r=bytearray(16);r[:6]=b"AXS!\x02"+bytes([self.state])
        elif cmd==0x5a:
            assert n==40 and op in (7,8) and aux==0
            if op==7:self.state=2
            r=bytearray(40);r[:4]=b"AXF!";r[8:20]=b"TAKE0001.MID"
        else:raise AssertionError(cmd)
        m[dst:dst+n]=r
    def step(self):
        if self.cpu.pc==self.labels["frame_wait"]:self.m[RTC]=(self.m[RTC]+1)&255
        if self.cpu.pc==0xe459:
            self.sio();self.cpu.sp=(self.cpu.sp+1)&255;lo=self.m[0x100+self.cpu.sp]
            self.cpu.sp=(self.cpu.sp+1)&255;hi=self.m[0x100+self.cpu.sp];self.cpu.pc=((hi<<8|lo)+1)&65535
        else:self.cpu.step()
    def run(self,label,advance=False):
        if advance:self.step()
        for _ in range(300000):
            if self.cpu.pc==self.labels[label]:return
            self.step()
        raise AssertionError((label,hex(self.cpu.pc)))
    def tick(self):self.run("main",True)
    def key(self,k):self.m[CH]=k;self.tick()
    def notes(self,*events):self.events=list(events);self.tick()
def test():
    screens,glyphs=lesson_screens()
    assert len(screens)==6 and len(glyphs)<=64
    d=Machine();d.run("main");d.key(58);assert (0x5a,0,7) in d.ops and d.state==3
    d.key(33);d.key(58);assert d.ops.count((0x5a,0,7))==1
    assert check(demo_midi())[0]==0
    assert [note_name(n) for n in (0,1,12,60,61,66,72,127)]==["C-1","C#-1","C0","C4","C#4","F#4","C5","G9"]
    c=Machine();c.run("main")
    assert c.m[0x2f4]==FONT>>8 and c.get("active")==1
    assert "C MAJOR" in c.line(2)
    assert c.m[FONT+512:FONT+512+8]==list(glyphs[0])
    c.notes((9,0x90,60,100),(9,0x90,64,100))
    assert "PLAY THE TARGET" in c.line(18)
    c.notes((9,0x90,67,100))
    assert "CORRECT!" in c.line(18) and c.get("matched")==3
    c.notes((9,0x90,61,100))
    assert "WRONG: C#4" in c.line(18)
    c.notes((9,0x90,61,0))
    assert "CORRECT!" in c.line(18)
    c.notes((8,0x80,64,0))
    assert c.get("matched")==2 and "CORRECT!" not in c.line(18)
    c.notes((11,0xb0,123,0))
    assert sum(c.m[HELD:HELD+128])==0
    c.notes((9,0x90,72,100),(9,0x90,66,100),(9,0x90,61,100))
    assert "WRONG: C#4  F#4  C5" in c.line(18),c.line(18)
    c.notes((9,0x90,0,100),(9,0x90,1,100))
    assert "WRONG: C-1  C#-1 C#4  F#4" in c.line(18) and c.line(18)[37]=="+",c.line(18)
    c.notes((11,0xb0,123,0))
    c.notes((9,0x90,127,100),(9,0x90,127,0))
    assert "LAST WRONG: G9" in c.line(18),c.line(18)
    c.tick();assert "LAST WRONG: G9" in c.line(18)
    c.notes((9,0x90,60,100));assert "PLAY THE TARGET" in c.line(18)
    c.notes((11,0xb0,123,0))
    c.notes((9,0x90,66,100),(8,0x80,66,0))
    assert "LAST WRONG: F#4" in c.line(18)
    c.key(45);assert "PLAY THE TARGET" in c.line(18)
    c.notes((9,0x90,72,100),(8,0x80,72,0))
    assert "LAST WRONG: C5" in c.line(18)
    c.key(15);assert c.get("lesson")==1 and "D MINOR" in c.line(2) and "LAST WRONG" not in c.line(18)
    c.notes((9,0x90,62,100),(9,0x90,65,100),(9,0x90,69,100))
    assert "CORRECT!" in c.line(18)
    c.dropped=1;c.tick();assert "T TO RESET" in c.line(18)
    c.key(45);assert not c.get("lost")
    c.key(40);assert c.state==1 and "RECORD" in c.line(19)
    c.key(33);assert c.state==2 and "READY" in c.line(19)
    c.key(10);assert c.state==3 and "PLAYING MIDI" in c.line(18)
    c.key(33);c.key(62);assert (0x5a,0,8) in c.ops and "TAKE0001.MID" in c.line(23)
    c.m[CH]=28;c.run("restore",True);assert c.ops[-1]==(0x52,2,0)
    print("PASS six lessons, font, exact triads, note releases, wrong note names, fast taps, multiple pitches, octave extremes, loss/reset, record/replay, save-new and exit cleanup")
if __name__=="__main__":test()
