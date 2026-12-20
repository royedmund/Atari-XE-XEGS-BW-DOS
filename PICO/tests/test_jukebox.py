"""JUKEBOX instruction-level tests using py65, mocked SIO and VBI clock."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from py65.devices.mpu6502 import MPU
from build_jukebox import build, SCREEN, DL, CH, RTC, PM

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
                assert aux in (0,10)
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
def play(j):
    j.key(10);j.tick();j.tick()
    assert j.state==3
def test():
    for up,down in [(14,15),(142,143)]:
        x=Machine(0);x.tree={('A',):['a.mid','b.mid'],('B',):[]};x.run('main')
        x.key(35);assert x.get('selected')==0;x.key(21);assert x.get('selected')==0
        x.key(down);assert x.get('selected')==1
        x.key(up);assert x.get('selected')==0
        x.key(12);play(x);x.key(down);x.tick();x.tick();assert x.slot==2 and x.state==3
        x.key(up);x.tick();x.tick();assert x.slot==1 and x.state==3
        assert list(x.m[SCREEN+402:SCREEN+418])==list(range(82,98))
        assert list(x.m[0x8800+91*8:0x8800+92*8])==[0,28,34,34,34,34,28,0]  # channel 10
        for code in range(82,98):
            addr=0x8800+8*code
            assert [bool(v) for v in x.m[addr:addr+8]]==[0,1,1,1,1,1,1,0]

    j=Machine(0);j.tree={('A',):['midifile.mid'],('The Cars',):['a song.mid','second.midi'],('Empty',):[]}
    j.run('main')
    assert j.get('view')==1 and j.get('count')==3
    j.key(15);j.key(12)
    assert j.cwd==('The Cars',)
    play(j);assert j.selected_paths==[('The Cars','a song.mid')]
    j.peaks={0:127,15:100};j.timing=b'01:1002:20'+bytes([10]);j.advance(30);j.tick()
    assert j.m[PM+1024+117]==128 and j.m[PM+1792+117]==2
    assert '050%' in row(j,13) and '01:10 / 02:20' in row(j,12)
    j.key(56);j.key(11);assert j.cwd==('The Cars',)
    j.complete();j.tick();j.tick();j.tick();assert j.selected_paths[-1]==('The Cars','second.midi')
    j.complete();j.tick();assert not j.get('phase')
    j.key(11);assert j.get('view') and not j.cwd
    j.key(14);j.key(10);assert 'NO MIDI' in row(j,12)
    j.key(56);j.key(10);play(j);assert j.selected_paths[-1]==('A','midifile.mid')
    j.key(33);j.key(11);j.key(56);assert not j.get('count')
    for n in (1,2,6,7,64):
        j=Machine(n);j.run('main');j.key(14);assert j.get('selected')==n-1
        j.key(15);assert not j.get('selected')
        j.key(40);idx=j.labels['order'];assert sorted(j.m[idx:idx+n])==list(range(n))
        j.key(40);j.key(0);j.key(58);play(j);assert ('P',10) in j.ops
        j.key(33);j.key(14);play(j);j.complete();j.tick();j.tick();j.tick();assert j.slot==1
        j.key(33)
        for key,id in zip([31,30,26,24,29],[1,2,3,4,8]):
            j.key(key);assert j.profile==id and 'MISMATCH' not in row(j,2)
        j.cpu.stPushWord(0x1fff);j.labels['end']=0x2000;j.m[CH]=28;j.run('end')
        assert j.m[0x22f]==34 and j.m[0x2f4]==0xe4 and j.m[0xd01d]==0
    for pal in [True,False]:
        j=Machine(2,pal);j.run('main');j.bad_slots={1:3,2:2};j.key(0);j.advance(65400-j.clock())
        j.key(10);j.tick();j.tick();assert j.get('phase')==4
        j.advance((250 if pal else 300)-2);j.tick();assert j.get('phase')==4
        j.tick();j.tick();j.tick();assert not j.get('phase') and j.slot==2
    j=Machine(1);j.folder_protocol=False;j.run('hold');assert '0.7.18' in row(j,12)
    print('PASS JUKEBOX 2.3')
if __name__=='__main__':test()
