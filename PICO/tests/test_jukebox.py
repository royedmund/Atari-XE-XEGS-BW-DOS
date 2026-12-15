"""JUKEBOX instruction-level tests using py65, mocked SIO and VBI clock."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from py65.devices.mpu6502 import MPU
from build_jukebox import build, SCREEN, DL, CH, RTC, ROM_FONT, BLUE, TEXT_LUMA, PMBASE, PM_PLAYERS, PM_COLORS, PM_TOP, PM_BOTTOM, PM_SWATCH

class Machine:
    def __init__(self,n=20):
        self.cpu=MPU()
        self.m=self.cpu.memory
        data,self.labels=build()
        p=2
        while p<len(data):
            lo=int.from_bytes(data[p:p+2],'little')
            hi=int.from_bytes(data[p+2:p+4],'little')
            p+=4
            self.m[lo:hi+1]=data[p:p+hi-lo+1]
            p+=hi-lo+1
        self.cpu.pc=self.labels['start']
        self.m[0xd20a]=157
        self.m[0x22f]=0x22
        self.m[0x2f4]=0xe4
        self.m[0x2f3]=0
        self.m[0x2c5]=0x02
        self.m[0x2c6]=0x36
        self.m[0x2c8]=0x00
        self.m[0x26f]=0x04
        self.m[0x2c0:0x2c4]=[0x22,0x44,0x66,0x88]
        self.files=[f'SONG{i+1:04d}.MID' for i in range(n)]
        self.state=0
        self.usb=1
        self.slot=0
        self.ops=[]
        self.vel=0
        self.peaks={}
        self.err=0
        self.bad_slots={}
    def get(self,name): return self.m[self.labels[name]]
    def step(self):
        self.m[RTC]=(self.m[RTC]+1)&255
        if self.cpu.pc==0xe459:
            self.sio()
            self.cpu.sp=(self.cpu.sp+1)&255
            lo=self.m[0x100+self.cpu.sp]
            self.cpu.sp=(self.cpu.sp+1)&255
            hi=self.m[0x100+self.cpu.sp]
            self.cpu.pc=((hi<<8|lo)+1)&65535
        else:self.cpu.step()
    def run(self,label,advance=False):
        if advance:self.step()
        target=self.labels[label]
        for _ in range(500000):
            if self.cpu.pc==target:return
            self.step()
        raise AssertionError(f'timed out: {label}, pc={self.cpu.pc:04x}')
    def tick(self):self.run('main',True)
    def key(self,k):
        self.m[CH]=k
        self.tick()
    def sio(self):
        m=self.m
        c=chr(m[0x302]);aux=m[0x30a]
        n=m[0x308]|m[0x309]<<8
        assert m[0x300:0x302]==[0x6d,1] and m[0x30b]==0
        self.ops.append((c,aux))
        r=bytearray(n);m[0x303]=1
        if c=='D':
            assert n==40
            r[:4]=b'DIR!'
            r[5]=len(self.files);r[6]=aux
            if aux:
                s=self.files[aux-1].encode()
                r[8:8+len(s)]=s
        elif c=='V':
            assert n==56
            r[:4]=b'TRK!'
            r[4:8]=bytes([self.state,self.err,self.slot,self.usb])
            r[9]=self.vel
            for ch,v in self.peaks.items():r[9+3*ch]=v
            self.peaks.clear()
            self.vel=0
        else:
            assert n==8
            r[:4]=b'PLAY'
            if c=='N':
                assert 1<=aux<=len(self.files) and self.usb!=2
                self.slot=aux;self.state=1;self.err=0
            elif c=='P':
                assert self.state==2 and self.usb in (1,3)
                self.state=3;self.usb=2
            elif c=='X':
                if self.state==3:self.state=5;self.usb=3
            else:raise AssertionError(c)
            r[4:8]=bytes([self.state,self.err,self.slot,self.usb])
            if c=='N':
                self.err=self.bad_slots.get(aux,0);self.state=6 if self.err else 2
        p=m[0x304]|m[0x305]<<8
        m[p:p+n]=r
    def complete(self):
        self.state=4;self.usb=3

def test():
    c=Machine()
    c.run('main')
    assert c.get('count')==20 and c.get('selected')==0
    assert c.m[DL:DL+32]==[0x70]*3+[0x42,SCREEN&255,SCREEN>>8]+[2]*23+[0x41,DL&255,DL>>8]
    assert c.m[0x2f4]==ROM_FONT and c.m[0x2f3]==2
    assert c.m[0x2c5]==TEXT_LUMA and c.m[0x2c6]==BLUE and c.m[0x2c8]==BLUE
    assert c.m[0x22f]==0x3a and c.m[0xd01d]==2 and c.m[0xd407]==PMBASE>>8
    assert c.m[0x26f]==1 and c.m[0x2c0:0x2c4]==list(PM_COLORS)
    assert c.m[0xd01b]==1 and c.m[0xd012:0xd016]==list(PM_COLORS)
    assert c.m[0x4d:0x50]==[0,0xfe,0]
    for player in range(4):
        start=PM_PLAYERS+player*256
        assert c.m[start+PM_SWATCH:start+PM_SWATCH+4]==[255]*4
    assert c.m[0xd000:0xd004]==[52,68,84,100] and c.m[0xd008:0xd00c]==[1]*4
    title='PICO MIDI JUKEBOX V0.5'
    assert c.m[SCREEN+1:SCREEN+1+len(title)]==[ord(x)-32 for x in title]
    assert c.m[SCREEN+4*40+19]&128
    c.key(10);c.tick()
    assert c.state==3 and c.slot==1
    c.m[0xd012:0xd016]=[14]*4;c.m[0x2c0:0x2c4]=[14]*4;c.m[0xd01b]=0
    c.m[0x4d:0x50]=[128,0xf6,0xff]
    c.vel=127;c.peaks={1:127,4:127,8:127,15:127};c.tick()
    assert c.m[0xd012:0xd016]==list(PM_COLORS) and c.m[0x2c0:0x2c4]==list(PM_COLORS)
    assert c.m[0xd01b]==1 and c.m[0x4d:0x50]==[0,0xfe,0]
    assert c.get('levels')==8
    for player,bits in enumerate([0xa0,0x80,0x80,0x02]):
        start=PM_PLAYERS+player*256
        assert c.m[start+PM_TOP:start+PM_BOTTOM]==[bits]*64
        assert not any(c.m[start:start+PM_TOP]+c.m[start+PM_BOTTOM:start+PM_SWATCH]+c.m[start+PM_SWATCH+4:start+256])
        assert c.m[start+PM_SWATCH:start+PM_SWATCH+4]==[255]*4
    assert all(c.m[SCREEN+y*40+1]==0 for y in range(5,13))
    c.tick()
    assert c.get('levels')==7 and c.m[PM_PLAYERS+PM_TOP:PM_PLAYERS+PM_TOP+8]==[0]*8
    assert c.m[PM_PLAYERS+PM_TOP+8:PM_PLAYERS+PM_BOTTOM]==[0xa0]*56
    c.complete();c.tick();c.tick();c.tick()
    assert c.state==3 and c.slot==2
    c.key(35);c.tick()
    assert c.slot==3 and c.state==3
    c.key(21);c.tick()
    assert c.slot==2 and c.state==3
    c.key(33)
    assert c.state==5 and c.get('intent')==0
    c.key(40)
    order=c.m[c.labels['order']:c.labels['order']+20]
    assert sorted(order)==list(range(20)) and order[0]==1
    c.key(40)
    assert c.get('pos')==1
    for _ in range(15):c.key(35)
    assert c.get('selected')==16 and c.m[SCREEN+4*40+19]&128
    c.key(21)
    assert c.get('selected')==15 and c.m[SCREEN+19*40+19]&128
    d=Machine(1);d.run('main');d.key(10);d.tick()
    d.complete();d.tick();assert d.get('intent')==0
    d.key(0);d.key(10);d.tick();d.complete();d.tick();d.tick();d.tick()
    assert d.state==3 and d.slot==1
    d.m[CH]=28;d.run('restore',True)
    assert d.state==5
    for _ in range(2000):
        if d.cpu.pc==1:break
        d.step()
    assert d.cpu.pc==1
    assert d.m[0x2f4]==0xe4 and d.m[0x2f3]==0
    assert d.m[0x2c5]==0x02 and d.m[0x2c6]==0x36 and d.m[0x2c8]==0
    assert d.m[0xd01d]==0 and d.m[0xd000:0xd004]==[0]*4
    assert d.m[0x26f]==4 and d.m[0x2c0:0x2c4]==[0x22,0x44,0x66,0x88]
    assert d.m[0xd01b]==4 and d.m[0xd012:0xd016]==[0x22,0x44,0x66,0x88]
    e=Machine(0);e.run('wait_exit')
    assert not any(x[0]=='N' for x in e.ops)
    f=Machine();f.m[0x22f]=0x3a
    for _ in range(200):
        if f.cpu.pc==1:break
        f.step()
    assert f.cpu.pc==1 and not f.ops and f.m[0x22f]==0x3a
    # Failed files stop by default, or skip only file/size/SMF errors.
    g=Machine(3);g.bad_slots={1:3};g.run('main');g.key(10);g.tick()
    assert g.get('intent')==0 and g.slot==1
    assert g.m[SCREEN+16*40+7:SCREEN+16*40+15]==[ord(x)-32 for x in 'SMF ERR ']
    g.key(62);g.key(10)
    for _ in range(4):g.tick()
    assert g.state==3 and g.slot==2
    h=Machine(3);h.bad_slots={1:2,2:1,3:3};h.run('main');h.key(62);h.key(0);h.key(10)
    for _ in range(12):h.tick()
    assert h.get('intent')==0 and [aux for op,aux in h.ops if op=='N']==[1,2,3]
    u=Machine(2);u.bad_slots={1:4};u.run('main');u.key(62);u.key(10);u.tick()
    assert u.get('intent')==0 and u.slot==1
    assert u.m[SCREEN+16*40+7:SCREEN+16*40+15]==[ord(x)-32 for x in 'USB ERR ']
    print('PASS: optional bounded skip, error descriptions, USB errors stop')
    print('PASS: native text display, blue palette, four PMG colors, meter masks and decay, browser, playback, auto advance, next/previous, stop, shuffle, page highlight, loop, empty, exit')

if __name__=='__main__':test()
