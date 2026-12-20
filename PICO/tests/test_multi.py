"""JUKEBOX instruction-level tests using py65, mocked SIO and VBI clock."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from py65.devices.mpu6502 import MPU
from build_multi import build, SCREEN, DL, CH, RTC, PM

from midi_profiles import load,record
profiles={d['id']:d for d in load().values()}

class Machine:
    def __init__(self,n=20,pal=True):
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
        self.m[0x62]=int(pal)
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
        self.folder_protocol=True
        self.cwd=()
        self.tree={}
        self.directory_ops=[]
        self.selected_paths=[]
        self.truncated=False
        self.state=0
        self.usb=1
        self.slot=0
        self.ops=[]
        self.rt=False
        self.timing=b"00:0003:42"+bytes([0])
        self.legacy=False
        self.profile=0
        self.unit=255
        self.profile_fault=None
        self.vel=0
        self.peaks={}
        self.err=0
        self.bad_slots={}
    def get(self,name): return self.m[self.labels[name]]
    def clock(self):return (self.m[RTC-1]<<8)|self.m[RTC]
    def advance(self,n):
        v=(self.clock()+n)&65535
        self.m[RTC-1]=v>>8;self.m[RTC]=v&255
    def step(self):
        if self.cpu.pc==self.labels['frame_wait']:self.advance(1)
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
        assert m[0x300:0x302]==[0x6d,1] and (c in ('l','D','N') or m[0x30b]==0)
        self.ops.append((c,aux))
        r=bytearray(n);m[0x303]=1
        if c=='s':
            assert n==40
            if not self.rt:
                m[0x303]=139
                return
            r[:4]=b'RT1!'
            r[4:8]=bytes([self.state,self.err,self.slot,self.usb])
            if aux:
                r[8]=self.vel
                for ch,v in self.peaks.items():r[8+ch]=v
                self.peaks.clear()
                self.vel=0
                r[24:35]=self.timing or b'00:0000:00\x00'
            r[36]=1
            r[38]=aux
        elif c=='l':
            assert aux==16 and n==76
            if self.profile_fault=='offline':
                m[0x303]=139
                return
            if m[0x30b] and self.profile_fault!='ignored':
                self.profile=m[0x30b]
                self.unit=255
            r[:11]=b'GSH!'+bytes([1,3,0,16,59,0,1])
            if self.profile:r[10:68]=record(profiles[self.profile])
            r[68]=self.unit
            if self.profile_fault=='corrupt':r[12]^=1
        elif c=='D':
            assert n==40
            r[:4]=b'DIR!'
            op=m[0x30b];self.directory_ops.append((op,aux))
            if op and not self.folder_protocol:
                m[0x303]=139
                return
            if op in (0,1) and not aux:self.cwd=()
            def subfolders():
                return [x[-1] for x in self.tree if x[:-1]==self.cwd]
            if op==4:
                if len(self.cwd)>=1:r[4]=4
                else:self.cwd+= (subfolders()[aux-1],)
                aux=0
            elif op==5:
                self.cwd=self.cwd[:-1];aux=0
            listing=subfolders() if op==3 else self.tree[self.cwd] if self.cwd else self.files
            r[5]=min(64,len(listing));r[6]=aux
            r[7]=int(self.truncated or len(listing)>64)+2*bool(self.cwd)
            if op and not aux and not self.cwd and not self.files and subfolders():r[7]|=4
            if aux:
                s=listing[aux-1].encode()
                r[8:8+len(s)]=s
            elif op:
                s=(self.cwd[-1] if self.cwd else '/MIDI').encode()[:32]
                r[8:8+len(s)]=s
        elif c=='M':
            assert n==40 and aux==1
            if self.timing is None:
                m[0x303]=139
                return
            r[:16]=b'META'+self.timing+bytes([1])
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
                songs=self.tree[self.cwd] if self.cwd else self.files
                assert 1<=aux<=len(songs) and self.usb!=2
                assert m[0x30b]==int(self.folder_protocol)
                self.selected_paths.append(self.cwd+(songs[aux-1],))
                self.slot=aux;self.state=1;self.err=0
            elif c=='P':
                assert aux in (80,81,82,83)
                if aux and self.legacy:
                    m[0x303]=139
                    return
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
    def finish_wait(self):
        assert self.get('pending')==3
        deadline=(self.get('deadline_hi')<<8)|self.get('deadline_lo')
        self.advance((deadline-self.clock())&65535)
        self.tick()
    def complete(self):
        self.state=4;self.usb=3

def row(j,y):
    return ''.join(chr((v&127)+32) for v in j.m[SCREEN+40*y:SCREEN+40*y+40])
def show(j):
    for y in range(19):print(row(j,y))
def play(j):
    j.key(10);j.tick();j.tick()
    assert j.state==3

for mode in (0,2):
    for mute in (0,1):
        x=Machine(0);x.tree={('The Cars',):['a song.mid','next.mid']};x.run('main')
        x.key(12)
        x.key(30 if mode else 31)
        if mute:x.key(58)
        play(x)
        assert ('P',80+mode+mute) in x.ops
        x.key(31 if mode else 30)
        assert x.get('route')==mode
        x.key(15);x.tick();x.tick();assert x.slot==2
        x.key(14);x.tick();x.tick();assert x.slot==1
        x.key(33);assert x.get('phase')==0
        x.key(31);assert x.get('route')==0
print('PASS native 6502 navigation, mode lock, drum mute, all four commands')
