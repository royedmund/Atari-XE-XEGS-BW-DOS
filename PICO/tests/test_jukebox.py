"""JUKEBOX instruction-level tests using py65, mocked SIO and VBI clock."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from py65.devices.mpu6502 import MPU
from build_jukebox import build, SCREEN, DL, CH, RTC, layout, BLUE, TEXT_LUMA, PMBASE, PM_PLAYERS, PM_COLORS, PM_TOP, PM_BOTTOM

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
        if c=='l':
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
                if len(self.cwd)>=8:r[4]=4
                else:self.cwd+= (subfolders()[aux-1],)
                aux=0
            elif op==5:
                self.cwd=self.cwd[:-1];aux=0
            listing=subfolders() if op==3 else self.tree[self.cwd] if self.cwd else self.files
            r[5]=min(64,len(listing));r[6]=aux
            r[7]=int(self.truncated or len(listing)>64)+2*bool(self.cwd)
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

def test_scroll():
    j=Machine(2);j.files[0]='Recovery Playback Demo.mid';j.run('main')
    def label():
        return ''.join(chr((x&127)+32) for x in j.m[SCREEN+185:SCREEN+199])
    assert label()=='RECOVERY PLAYB'
    for _ in range(12):j.advance(56);j.tick()
    assert label()=='YBACK DEMO.MID' and j.m[SCREEN+199]==layout.RIGHT
    assert len([op for op in j.ops if op[0]=='D'])==3
    j.advance(60);j.tick();assert label()=='RECOVERY PLAYB'
    j.key(35);assert j.get('scroll_max')==0
    print('PASS cached scrolling, rail integrity, no directory refetch and selection reset')

def test_time():
    for pal in [True,False]:
        j=Machine(1,pal)
        def row(n):
            return ''.join(chr((v&127)+32) for v in j.m[SCREEN+40*n:SCREEN+40*(n+1)])
        j.run('main')
        assert '--:-- / --:--' in row(11)
        j.key(10);j.tick()
        assert '00:00 / 03:42' in row(11) and j.ops.count(('M',1))==1
        j.tick();assert j.ops.count(('M',1))==1
        j.advance(200)
        for i in range(21):
            j.timing=b'01:5103:42'+bytes([i])
            j.advance(25);j.tick()
            assert '01:51 / 03:42' in row(11)
            assert j.m[SCREEN+481:SCREEN+519]==[layout.CAP_L]+[
                layout.FILL+min(8,max(0,288*i//20-8*x)) for x in range(36)]+[layout.CAP_R]
        j.timing=b'03:4203:42'+bytes([20]);j.complete();j.tick()
        assert '03:42 / 03:42' in row(11) and j.get('intent')==0
        j.key(62);assert 'SKIP OFF' in row(13)
        j.key(62);assert 'SKIP ON' in row(13)
    for invalid in [None,b'00:6003:42'+bytes([0]),b'00:0003:42'+bytes([21])]:
        j=Machine(2);j.timing=invalid;j.run('main');j.key(10);j.tick()
        j.advance(50);j.tick()
        assert j.state==3 and j.ops.count(('M',1))==1 and '--:-- / --:--' in row(11)
        j.timing=b'00:0004:12'+bytes([0]);j.key(35);j.tick()
        assert '00:00 / 04:12' in row(11)
        j.key(33);assert '00:00 / 04:12' in row(11)
        j.key(21);assert '--:-- / --:--' in row(11)
    print('PASS timing, all 21 bar levels, PAL/NTSC, end, skip, stop, change, malformed data and NAK')

def test_profiles():
    j=Machine()
    def banner():return ''.join(chr((v&127)+32) for v in j.m[SCREEN+80:SCREEN+120])
    j.profile=1
    j.unit=16
    j.run('main')
    assert 'ID MATCH 10' in banner(),banner()
    j.unit=32;j.key(10);assert 'MISMATCH' in banner();j.key(33)
    for n,key in enumerate((31,30,26,24),1):
        j.key(key)
        assert j.profile==n and profiles[n]['label'] in banner(),banner()
        assert [bool(j.m[SCREEN+40+x]&128) for x in (1,11,21,31)]==[n==i for i in range(1,5)]
    j.key(29)
    assert j.profile==8 and 'GENERAL MIDI' in banner(),banner()
    j.key(58);j.key(10);j.tick()
    assert j.state==3 and j.get('mute10') and ('P',10) in j.ops
    before=len(j.ops)
    j.key(31);j.complete();j.tick();j.tick();j.tick()
    assert j.profile==8 and j.slot==2 and ('P',10) in j.ops[before:]
    assert all(op!='l' for op,_ in j.ops[before:])
    j.key(33);j.profile_fault='offline';j.key(29)
    assert '0.7.9' in banner()
    for fault in ('ignored','corrupt','offline'):
        j.profile_fault=fault
        j.key(31)
        assert ('OFFLINE' if fault=='offline' else 'MISMATCH') in banner(),banner()
    j.key(10);j.tick()
    assert j.state==3
    before=len(j.ops)
    j.key(24);j.tick()
    assert all(c=='V' for c,_ in j.ops[before:])
    j.key(33);j.profile_fault=None;j.key(24)
    assert j.profile==4
    j=Machine();j.profile=7;j.run('main')
    assert j.profile==7 and 'OTHER DEVICE' in banner()
    print('PASS JUKEBOX profile read, five selections, mismatch, legacy playback, busy, RD-6 preserved')

def test_drums():
    j=Machine(3)
    def line(row):return ''.join(chr((v&127)+32) for v in j.m[SCREEN+40*row:SCREEN+40*(row+1)])
    def plays():return [aux for c,aux in j.ops if c=='P']
    j.run('main')
    assert 'D RD-6 CH10 ON ' in line(16)
    j.key(58)
    assert 'CH10 OFF' in line(16)
    j.key(10);j.tick()
    assert plays()==[10] and j.state==3
    j.key(58)
    assert 'CH10 OFF' in line(16)
    j.complete();j.tick();j.tick();j.tick()
    assert plays()==[10,10] and j.slot==2
    j.key(33);j.key(58);j.key(10);j.tick()
    assert plays()==[10,10,0] and j.state==3
    j.key(33);j.legacy=True;j.key(58);j.key(10);j.tick();j.tick()
    assert plays()[-1]==10 and j.state!=3 and j.get('intent')==0
    assert 'MUTE FAILED' in line(2)
    j.key(58);j.key(10);j.tick()
    assert plays()[-1]==0 and j.state==3
    print('PASS RD-6 toggle, playing lockout, automatic advance, legacy mute rejection and recovery')

def test():
    test_drums()
    test_profiles()
    j=Machine(64)
    j.run('main')
    for index in range(64):
        row=SCREEN+40*(4+index%6)
        assert j.m[row+23:row+39]==[128+ord(c)-32 for c in ('> '+j.files[index]).ljust(16)]
        assert j.m[row+22]==layout.DIVIDER and j.m[row+39]==layout.RIGHT
        if index==63:
            assert j.m[row+63:row+79]==[0]*16
        j.key(35)
    assert j.get('selected')==0
    print('PASS all 64 selections, partial last page, wrap and rails')
    c=Machine()
    c.run('main')
    assert c.get('count')==20 and c.get('selected')==0
    assert c.m[DL:DL+3]==[0x70]*3
    ptr=DL+3
    rows=[]
    y=0
    while c.m[ptr]!=0x41:
        op,lo,hi=c.m[ptr:ptr+3]
        addr=lo+256*hi
        if op==0x42:
            assert addr==SCREEN+40*len(rows)
            rows.append(y)
            y+=8
        else:
            assert op==0x4f and layout.LINES<=addr<=layout.LINES+80
            y+=1
        ptr+=3
    assert y==192 and tuple(rows)==layout.ROWS and c.m[ptr+1:ptr+3]==[DL&255,DL>>8]
    assert c.m[0x2f4]==layout.FONT>>8 and c.m[0x2f3]==2
    assert c.m[0x2c5]==TEXT_LUMA and c.m[0x2c6]==BLUE and c.m[0x2c8]==BLUE
    assert c.m[0x22f]==0x3a and c.m[0xd01d]==2 and c.m[0xd407]==PMBASE>>8
    assert c.m[0x26f]==1 and c.m[0x2c0:0x2c4]==list(PM_COLORS)
    assert c.m[0xd01b]==1 and c.m[0xd012:0xd016]==list(PM_COLORS)
    assert c.m[0x4d:0x50]==[0,0xfe,0]
    for player in range(4):
        assert not any(c.m[PM_PLAYERS+player*256:PM_PLAYERS+(player+1)*256])
    assert c.m[0xd000:0xd004]==[57,77,97,117] and c.m[0xd008:0xd00c]==[1]*4
    assert ''.join(chr((v&127)+32) for v in c.m[SCREEN:SCREEN+40]).strip()=='PICO  /  MIDI JUKEBOX'.ljust(35)+'1.0'
    assert c.m[SCREEN]&128 and c.m[SCREEN+14*40+1]&128
    assert c.m[SCREEN+4*40+23]&128
    c.key(10);c.tick()
    assert c.state==3 and c.slot==1
    c.err=128;c.tick();assert c.m[SCREEN+451]==ord('*')-32
    c.err=0;c.tick();assert c.m[SCREEN+451]==0
    c.m[0xd012:0xd016]=[14]*4;c.m[0x2c0:0x2c4]=[14]*4;c.m[0xd01b]=0
    c.m[0x4d:0x50]=[128,0xf6,0xff]
    c.vel=127;c.peaks={1:127,4:127,8:127,15:127};c.tick()
    assert c.m[0xd012:0xd016]==list(PM_COLORS) and c.m[0x2c0:0x2c4]==list(PM_COLORS)
    assert c.m[0xd01b]==1 and c.m[0x4d:0x50]==[0,0xfe,0]
    assert c.get('levels')==12
    for player,bits in enumerate([0xa0,0x80,0x80,0x02]):
        start=PM_PLAYERS+player*256
        assert c.m[start+PM_TOP:start+PM_BOTTOM]==[bits,bits,bits,0]*12
        assert not any(c.m[start:start+PM_TOP]+c.m[start+PM_BOTTOM:start+256])
    assert all(c.m[SCREEN+y*40+1]==0 for y in range(5,10))
    c.tick()
    assert c.get('levels')==11 and c.m[PM_PLAYERS+PM_TOP:PM_PLAYERS+PM_TOP+4]==[0]*4
    assert c.m[PM_PLAYERS+PM_TOP+4:PM_PLAYERS+PM_BOTTOM]==[0xa0,0xa0,0xa0,0]*11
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
    assert c.get('selected')==16 and c.m[SCREEN+8*40+23]&128
    c.key(21)
    assert c.get('selected')==15 and c.m[SCREEN+7*40+23]&128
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
    e=Machine(0);e.run('main');e.key(10);e.key(24);assert e.profile==4
    assert not any(x[0]=='N' for x in e.ops)
    f=Machine();f.m[0x22f]=0x3a
    for _ in range(200):
        if f.cpu.pc==1:break
        f.step()
    assert f.cpu.pc==1 and not f.ops and f.m[0x22f]==0x3a
    # Five-second skip delay, both standards, including 16-bit wrap.
    for pal,ticks in [(True,250),(False,300)]:
        g=Machine(3,pal);g.bad_slots={1:3};g.run('main')
        assert g.get('skipflag')==1
        g.advance(65520-g.clock());g.key(10);before=g.clock();g.tick()
        deadline=(g.get('deadline_hi')<<8)|g.get('deadline_lo')
        assert (deadline-before)&65535==ticks
        assert g.get('intent')==1 and g.get('pending')==3 and g.slot==1
        assert g.m[SCREEN+11*40+3:SCREEN+11*40+11]==[ord(x)-32 for x in 'SMF ERR ']
        assert g.m[SCREEN+11*40+25:SCREEN+11*40+32]==[ord(x)-32 for x in 'WAIT 5S']
        g.advance((deadline-g.clock()-1)&65535);g.tick()
        assert g.get('pending')==3 and g.slot==1
        g.tick()
        assert g.get('pending')==1 and g.get('selected')==1
        assert g.m[SCREEN+11*40+25:SCREEN+11*40+32]==[ord(x)-32 for x in '--:-- /']
        g.tick();g.tick();assert g.state==3 and g.slot==2
    h=Machine(3);h.bad_slots={1:2,2:1,3:3};h.run('main');h.key(0);h.key(10);h.tick()
    for i in range(3):
        assert h.slot==i+1
        h.finish_wait()
        if i<2:h.tick();h.tick()
    assert h.get('intent')==0 and [aux for op,aux in h.ops if op=='N']==[1,2,3]
    for key in [33,62]:
        k=Machine(2);k.bad_slots={1:3};k.run('main');k.key(10);k.tick()
        k.key(key);k.advance(400);k.tick()
        assert k.get('intent')==0 and k.slot==1
        assert k.m[SCREEN+11*40+25:SCREEN+11*40+32]==[ord(x)-32 for x in '--:-- /']
    k=Machine(2);k.bad_slots={1:3};k.run('main');k.key(10);k.tick();k.key(35);k.tick()
    assert k.state==3 and k.slot==2
    k=Machine(2);k.bad_slots={1:3};k.run('main');k.key(10);k.tick()
    k.m[CH]=28;k.run('restore',True)
    u=Machine(2);u.bad_slots={1:4};u.run('main');u.key(10);u.tick()
    assert u.get('intent')==0 and u.slot==1
    assert u.m[SCREEN+11*40+3:SCREEN+11*40+11]==[ord(x)-32 for x in 'USB ERR ']
    print('PASS: PAL/NTSC five-second delayed skip, RTC wrap, cancel, bounded pass, error descriptions, USB errors stop')
    print('PASS: native text display, blue palette, four PMG colors, meter masks and decay, browser, playback, auto advance, next/previous, stop, shuffle, page highlight, loop, empty, exit')

def test_folders():
    j=Machine(2)
    j.tree={
        ('The Cure',):['SAME.MID','SECOND.MIDI'],
        ('The Cure','Live Recordings With Long Names'):['SAME.MID'],
        ('Empty',):[],
        ('Only Folders',):[],
        ('Only Folders','Child'):['CHILD.MID'],
    }
    def row(n):
        return ''.join(chr((v&127)+32) for v in j.m[SCREEN+40*n:SCREEN+40*(n+1)])
    j.run('main')
    assert 'T /MIDI' in row(3)
    assert 'F DIRS' in row(15) and 'U UP' in row(16)
    j.key(56)
    assert j.get('view')==1 and j.get('count')==3
    assert 'THE CURE' in row(4) and 'P OPEN' in row(14) and 'F TRACKS' in row(15)
    assert not j.selected_paths
    j.key(10)
    assert j.cwd==('The Cure',) and 'T THE CURE' in row(3)
    assert 'SAME.MID' in row(4)
    j.key(10);j.tick();assert j.state==3 and j.selected_paths[-1]==('The Cure','SAME.MID')
    before=list(j.directory_ops)
    j.key(56);j.key(11);assert j.directory_ops==before
    j.complete();j.tick();j.tick();j.tick()
    assert j.selected_paths[-1]==('The Cure','SECOND.MIDI')
    j.complete();j.tick()
    assert j.get('intent')==0 and len(j.selected_paths)==2
    j.key(56);assert j.get('count')==1 and 'LIVE RECORDING' in row(4)
    j.key(12);assert j.cwd==('The Cure','Live Recordings With Long Names')
    j.key(10);j.tick();assert j.selected_paths[-1]==j.cwd+('SAME.MID',)
    j.key(33);j.key(11);assert j.cwd==('The Cure',)
    j.key(11);assert j.cwd==() and j.get('count')==2
    j.key(56);j.key(35);j.key(10)
    assert j.cwd==('Empty',) and j.get('count')==0 and 'NO MIDI' in row(11)
    j.key(56);assert j.get('count')==0 and 'NO DIRS' in row(11)
    j.key(11);assert not j.cwd
    j.key(56);j.key(21);j.key(10)
    assert j.cwd==('Only Folders',) and j.get('count')==0
    j.key(56);j.key(10);assert j.cwd==('Only Folders','Child')
    j.key(10);j.tick();assert j.selected_paths[-1]==j.cwd+('CHILD.MID',)
    # Legacy firmware uses the original AUX2=0 root-only commands.
    old=Machine(1);old.folder_protocol=False;old.run('main')
    assert old.get('folder_ok')==0 and old.get('count')==1
    old.key(56);old.key(10);old.tick()
    assert old.state==3 and old.selected_paths==[('SONG0001.MID',)]
    # Root-only browsable card can still enter folders if it has zero songs.
    z=Machine(0);z.tree={('Folder',):['ONE.MID']};z.run('main')
    z.key(56);z.key(12);assert z.get('count')==1
    z.key(10);z.tick();assert z.selected_paths==[('Folder','ONE.MID')]
    # Folder list independently truncates, allows all 64 entries and wraps.
    q=Machine(0);q.tree={(f'DIR{i}',):[] for i in range(65)};q.run('main')
    q.key(56);assert q.get('count')==64 and q.m[SCREEN+11*40+18]==ord('+')-32
    q.key(21);assert q.get('selected')==63
    q.key(35);assert q.get('selected')==0
    # Maximum depth rejected without leaving the current directory.
    q=Machine(0);q.tree={('D',)*i:[] for i in range(1,10)};q.run('main')
    for i in range(8):q.key(56);q.key(10)
    q.key(56);q.key(10);assert len(q.cwd)==8 and q.get('view')==1
    assert 'PATH MAX' in ''.join(chr((v&127)+32) for v in q.m[SCREEN+440:SCREEN+480])
    q.key(11);assert len(q.cwd)==7
    print('PASS folder controls, nested duplicate filenames, stopped-only navigation, empty directories, limits, legacy fallback')

if __name__=='__main__':test_scroll();test_time();test();test_folders()
