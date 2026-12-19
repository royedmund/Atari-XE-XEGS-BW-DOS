"""Mocked SIO/6502 song tutor tests, no physical USB or ANTIC."""
import sys,struct
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from py65.devices.mpu6502 import MPU
from build_song_tutor import build,keyboard_bitmap,keyboard_patches,WHITE_KEYS,BLACK_KEYS,KEY_X,demo_timeline,demo_files,PHRASES,PITCH,STARTS,SCREEN,CH,RTC,BITMAP,HEIGHT,STRIDE,DL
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
        self.opened=[];self.truncated=0;self.elapsed=0
        self.cio_ops=[];self.editor_fail=False;self.sio_fail=False
        self.m[0x230]=0x20;self.m[0x231]=0x9c;self.m[0x6a]=0xa0
    def get(self,k):return self.m[self.labels[k]]
    def line(self,row):return "".join(chr((x&127)+32) for x in self.m[SCREEN+row*40:SCREEN+(row+1)*40])
    def sio(self):
        m=self.m;cmd=m[0x302];aux=m[0x30a];op=m[0x30b];dst=m[0x304]|m[0x305]<<8
        n=m[0x308]|m[0x309]<<8;self.ops.append((cmd,aux,op));m[0x303]=1
        r=bytearray(n)
        if cmd==0x52:
            assert n==64 and op==0
            if self.sio_fail and aux==4:m[0x303]=139;return
            r[:6]=b"RXM!\x01\x29";struct.pack_into("<I",r,8,self.dropped)
            if aux==4:
                events,self.events=self.events[:6],self.events[6:]
                r[6]=len(events);r[7]=len(self.events)
                for i,e in enumerate(events):r[16+8*i:24+8*i]=struct.pack("<I",i)+bytes(e)
            if aux==2:self.state=0
        elif cmd==0x59:
            assert n==16 and op==1
            if aux==1:self.state=2 if self.opened else 0
            if aux==2:self.state=3
            r[:6]=b"AXS!\x02"+bytes([self.state]);struct.pack_into("<I",r,8,self.elapsed)
        elif cmd==0x5a:
            assert n==40;r[:4]=b"AXF!"
            if op in (4,5,6):
                name=f"CHD{chr(65+op-4)}{aux:02}.MID"
                assert name in self.files
                self.opened.append(name);self.state=2
            elif op==0:
                r[5]=len(self.files);r[7]=self.truncated
                if aux:
                    b=self.files[aux-1].encode();r[8:8+len(b)]=b
            elif op==1:
                self.opened.append(self.files[aux-1]);self.state=2
            else:raise AssertionError(op)
        else:raise AssertionError(cmd)
        m[dst:dst+n]=r
    def cio(self):
        m=self.m;assert self.cpu.x==0
        cmd=m[0x342];self.cio_ops.append(cmd)
        if cmd==3:
            addr=m[0x344]|m[0x345]<<8
            assert bytes(m[addr:addr+3])==b"E:\x9b"
            assert (m[0x34a],m[0x34b])==(12,0)
            if self.editor_fail:self.cpu.y=146;return
            # Model OS reopening E: and rebuilding a display list whose old
            # memory was occupied by the XEX keyboard segment.
            m[0x230]=0x00;m[0x231]=0x9c;m[0x22f]=0x22
            m[0x58]=0x40;m[0x59]=0x9c
            m[0x9c00:0x9c03]=[0x70,0x70,0x70]
        elif cmd==11:
            assert self.cpu.a==0x7d and m[0x348]==m[0x349]==0
            m[0x9c40:0xa000]=[0]*960
        elif cmd!=12:raise AssertionError(cmd)
        self.cpu.y=1
    def step(self):
        if self.cpu.pc==self.labels["frame_wait"]:self.m[RTC]=(self.m[RTC]+1)&255
        if self.cpu.pc in (0xe459,0xe456):
            if self.cpu.pc==0xe459:self.sio()
            else:self.cio()
            self.cpu.sp=(self.cpu.sp+1)&255;lo=self.m[0x100+self.cpu.sp]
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
    assert len(PHRASES)==14 and len(demo_files())==17
    assert len(WHITE_KEYS)==36 and len(BLACK_KEYS)==25
    assert set(WHITE_KEYS)|set(BLACK_KEYS)==set(range(36,97))
    assert KEY_X[36]==16 and KEY_X[96]==296
    normal=keyboard_bitmap();assert len(normal)==3840
    patches=keyboard_patches();assert len(patches)==18
    for i,n in enumerate(PITCH.values()):
        b=bytearray(normal)
        for col,mask in patches[i*3:i*3+3]:
            for y,v in enumerate(mask):b[y*STRIDE+col]^=v
        assert bytes(b)==keyboard_bitmap(n)!=normal
    assert len(demo_timeline()[2])<256
    assert min(PITCH.values())==48 and max(PITCH.values())==57
    for n,data in demo_files().items():assert check(data)[0]==0,n
    c=Machine();c.run("main");assert "MARY HAD" in c.line(2)
    def graphic(n):
        assert bytes(c.m[BITMAP:BITMAP+HEIGHT*STRIDE])==keyboard_bitmap(n)
    assert c.get("target")==52
    assert "NEXT: E3" in c.line(5) and "FINGER: 3" in c.line(5),c.line(5)
    assert not any("STAFF" in c.line(i) or "CHORDS" in c.line(i) for i in range(24))
    assert c.m[DL+11]==0x4f and c.m[DL+12:DL+14]==[0,0x90]
    graphic(52)
    assert c.get("auto_next")==1 and "A AUTO: ON" in c.line(4)
    c.key(63);assert c.get("auto_next")==0 and "A AUTO: OFF" in c.line(4)
    c.tap(64);assert "WRONG: E4" in c.line(18) and c.get("step")==0;graphic(52)
    c.notes((9,0x90,52,90));assert "RELEASE" in c.line(18) and c.get("step")==0
    c.notes((9,0x90,52,90));assert c.get("step")==0
    c.notes((8,0x80,52,0));assert c.get("step")==1 and c.get("target")==50;graphic(50)
    c.notes((9,0x90,50,90),(9,0x90,48,90),(8,0x80,50,0),(8,0x80,48,0))
    assert c.get("step")==1
    for n in PHRASES[0][2][1:]:c.tap(PITCH[n])
    assert "PHRASE COMPLETE" in c.line(18);graphic(None)
    c.key(15);assert c.get("phrase")==1 and c.get("step")==0
    c.key(0);assert c.opened[-1]=="TUTM02.MID"
    c.tick();assert c.get("demo")==3;graphic(50)
    c.elapsed=2800;c.tick();graphic(52)
    c.elapsed=0
    c.tap(50);assert c.get("step")==0
    c.state=2;c.tick();c.tick();assert "YOUR TURN" in c.line(18);graphic(50)
    c.tap(50);assert c.get("step")==1
    c.key(58);assert c.opened[-1]=="TUTM00.MID"
    c.key(33);assert c.get("demo")==0
    c.key(30);assert c.get("phrase")==STARTS[1]
    c.key(46);assert c.get("whole")==1
    for _,_,notes,_,_ in PHRASES[STARTS[1]:STARTS[2]]:
        for n in notes:c.tap(PITCH[n])
    assert "SONG COMPLETE" in c.line(18);graphic(None)
    c.key(26);assert c.get("phrase")==STARTS[2]
    c.dropped=1;c.tick();assert "T TO RESET" in c.line(18)
    c.key(45);assert c.get("lost")==0
    c.files=["OTHER.MID"];c.key(0);c.tick();assert "DEMO NOT FOUND" in c.line(18)
    c.files=[];c.truncated=1;c.key(0);c.tick();assert "FIRST 64" in c.line(18)
    c.m[CH]=28;c.run("exit_return",True)
    assert c.ops[-1]==(0x52,2,0) and c.cio_ops==[12,3,11]
    assert c.m[0x230:0x232]==[0,0x9c] and c.m[0x58:0x5a]==[0x40,0x9c]
    assert c.m[0x9c40:0xa000]==[0]*960 and c.m[CH]==255 and c.m[0x6a]==0xa0
    # Default AUTO: next phrase directly on last correct release, including
    # repeated notes and a second phrase note in the same receive batch.
    a=Machine();a.run("main")
    for n in PHRASES[0][2][:-1]:a.tap(PITCH[n])
    a.notes((9,0x90,52,90));assert a.get("phrase")==0
    a.notes((8,0x80,52,0),(9,0x90,50,90),(8,0x80,50,0))
    assert a.get("phrase")==1 and a.get("step")==1 and a.get("target")==50
    assert "PHRASE 2/4" in a.line(3) and "A AUTO: ON" in a.line(4)
    a.key(63);assert a.get("auto_next")==0
    for n in PHRASES[1][2][1:]:a.tap(PITCH[n])
    assert a.get("phrase")==1 and "PHRASE COMPLETE" in a.line(18)
    a.key(63);assert a.get("phrase")==2 and a.get("step")==0
    for _,_,notes,_,_ in PHRASES[2:STARTS[1]]:
        for n in notes:a.tap(PITCH[n])
    assert a.get("phrase")==3 and "SONG COMPLETE" in a.line(18)
    a.tick();assert a.get("phrase")==3 and a.get("song")==0
    # ESC while a demonstration is active, and after a fatal SIO error.
    b=Machine();b.run("main");b.key(0);b.tick();assert b.get("demo")==3
    b.m[CH]=28;b.run("exit_return",True);assert b.ops[-1]==(0x52,2,0) and b.cio_ops==[12,3,11]
    f=Machine();f.run("main");f.sio_fail=True;f.run("fatal_wait",True)
    f.m[CH]=28;f.run("exit_return",True);assert f.ops[-1]==(0x52,2,0) and f.cio_ops==[12,3,11]
    g=Machine();g.run("main");g.editor_fail=True;g.m[CH]=28;g.run("exit_return",True)
    assert g.cio_ops==[12,3] and g.m[0x230:0x232]==[0x20,0x9c] and g.get("editor_status")==146
    print("PASS 61-key bitmap, XOR cue changes, mixed display list, demo timing, all MIDI demos, one octave, note/release scoring, wrong octave, extra notes, full/phrase playback, stop, whole song, loss, missing files, auto-next/manual, final phrase, CIO editor reset and error exits")
if __name__=="__main__":test()
