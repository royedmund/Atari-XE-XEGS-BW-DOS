"""Mocked SIO/6502 song tutor tests, no physical USB or ANTIC."""
import sys,struct
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from py65.devices.mpu6502 import MPU
from build_song_tutor import build,phrase_rows,demo_files,SONGS,PHRASES,PITCH,STARTS,SCREEN,CH,RTC,HELD
from check_midi import check
class Machine:
    def __init__(self):
        self.cpu=MPU();self.m=self.cpu.memory;data,self.labels=build()
        p=2
        while p<len(data):
            lo,hi=struct.unpack_from("<HH",data,p);p+=4
            n=hi-lo+1;self.m[lo:hi+1]=data[p:p+n];p+=n
        self.cpu.pc=self.labels["start"];self.m[0x22f]=0x22;self.m[0x2f4]=0xe0
        self.events=[];self.state=0;self.ops=[];self.dropped=0;self.files=["OTHER.MID"]+list(demo_files())
        self.opened=[];self.truncated=0
    def get(self,k):return self.m[self.labels[k]]
    def line(self,row):return "".join(chr((x&127)+32) for x in self.m[SCREEN+row*40:SCREEN+(row+1)*40])
    def sio(self):
        m=self.m;cmd=m[0x302];aux=m[0x30a];op=m[0x30b];dst=m[0x304]|m[0x305]<<8
        n=m[0x308]|m[0x309]<<8;self.ops.append((cmd,aux,op));m[0x303]=1
        r=bytearray(n)
        if cmd==0x52:
            assert n==64 and op==0;r[:6]=b"RXM!\x01\x29";struct.pack_into("<I",r,8,self.dropped)
            if aux==4:
                events,self.events=self.events[:6],self.events[6:]
                r[6]=len(events);r[7]=len(self.events)
                for i,e in enumerate(events):r[16+8*i:24+8*i]=struct.pack("<I",i)+bytes(e)
            if aux==2:self.state=0
        elif cmd==0x59:
            assert n==16 and op==1
            if aux==1:self.state=2 if self.opened else 0
            if aux==2:self.state=3
            r[:6]=b"AXS!\x02"+bytes([self.state])
        elif cmd==0x5a:
            assert n==40;r[:4]=b"AXF!"
            if op==0:
                r[5]=len(self.files);r[7]=self.truncated
                if aux:
                    b=self.files[aux-1].encode();r[8:8+len(b)]=b
            elif op==1:
                self.opened.append(self.files[aux-1]);self.state=2
            else:raise AssertionError(op)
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
        for _ in range(500000):
            if self.cpu.pc==self.labels[label]:return
            self.step()
        raise AssertionError((label,hex(self.cpu.pc)))
    def tick(self):self.run("main",True)
    def key(self,k):self.m[CH]=k;self.tick()
    def notes(self,*events):self.events=list(events);self.tick()
    def tap(self,n):self.notes((9,0x90,n,90),(9,0x90,n,0))
def test():
    rows,glyphs=phrase_rows()
    assert len(rows)==14 and len(glyphs)<=64 and len(demo_files())==17
    assert min(PITCH.values())==48 and max(PITCH.values())==57
    for n,data in demo_files().items():assert check(data)[0]==0,n
    c=Machine();c.run("main");assert "MARY HAD" in c.line(2)
    assert c.get("target")==52
    c.tap(64);assert "WRONG: E4" in c.line(18) and c.get("step")==0
    c.notes((9,0x90,52,90));assert "RELEASE" in c.line(18) and c.get("step")==0
    c.notes((9,0x90,52,90));assert c.get("step")==0
    c.notes((8,0x80,52,0));assert c.get("step")==1 and c.get("target")==50
    c.notes((9,0x90,50,90),(9,0x90,48,90),(8,0x80,50,0),(8,0x80,48,0))
    assert c.get("step")==1
    for n in PHRASES[0][2][1:]:c.tap(PITCH[n])
    assert "PHRASE COMPLETE" in c.line(18)
    c.key(35);assert c.get("phrase")==1 and c.get("step")==0
    c.key(0);assert c.opened[-1]=="TUTM02.MID"
    c.tick();assert c.get("demo")==3
    c.tap(50);assert c.get("step")==0
    c.state=2;c.tick();c.tick();assert "YOUR TURN" in c.line(18)
    c.tap(50);assert c.get("step")==1
    c.key(58);assert c.opened[-1]=="TUTM00.MID"
    c.key(33);assert c.get("demo")==0
    c.key(30);assert c.get("phrase")==STARTS[1]
    c.key(46);assert c.get("whole")==1
    for _,_,notes,_,_ in PHRASES[STARTS[1]:STARTS[2]]:
        for n in notes:c.tap(PITCH[n])
    assert "SONG COMPLETE" in c.line(18)
    c.key(26);assert c.get("phrase")==STARTS[2]
    c.dropped=1;c.tick();assert "T TO RESET" in c.line(18)
    c.key(45);assert c.get("lost")==0
    c.files=["OTHER.MID"];c.key(0);c.tick();assert "DEMO NOT FOUND" in c.line(18)
    c.files=[];c.truncated=1;c.key(0);c.tick();assert "FIRST 64" in c.line(18)
    c.m[CH]=28;c.run("restore",True);assert c.ops[-1]==(0x52,2,0)
    print("PASS all MIDI demos, one octave, note/release scoring, wrong octave, extra notes, full/phrase playback, stop, whole song, loss, missing files, exit")
if __name__=="__main__":test()
