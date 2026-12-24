"""Run both actual 6502 clients against a nested, asynchronous mock SD card."""
import sys
from pathlib import Path
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base.parent/'tests'))
from build import build,BARS
import test_jukebox as j

class Player(j.Machine):
    def __init__(self,multi,pal,empty=False,gaia=False,saa=False):
        self.gaia=gaia;self.saa=saa
        j.build=lambda:build(multi=multi,tree_random=True,gaia=gaia,saa=saa)
        super().__init__(0,pal)
        self.multi=multi or saa
        self.tree={('Empty',):[],('A',):['ONE.MID','TWO.MID'],
                   ('B',):[],('B','Deep'):['THREE.MIDI']}
        self.choices=[(('B','Deep'),1),(('A',),2),((),1),(('A',),1)]
        self.files=[];self.walk=None;self.starts=0;self.cancelled=0
        self.empty=empty;self.levels=bytes(16)
    def sio(self):
        m=self.m;op,aux=m[0x30b],m[0x30a];c=chr(m[0x302])
        if c=='D' and op==6:
            assert self.usb!=2 and m[0x308]==40
            self.ops.append(('random',aux))
            r=bytearray(40);r[:4]=b'DIR!'
            if aux==(3 if self.multi else 0):
                self.walk=1;self.starts+=1;r[4]=6
            elif aux==1:
                assert self.walk is not None
                if self.walk:
                    self.walk-=1;r[4]=6
                elif self.empty:r[4]=7;self.walk=None
                elif self.multi:
                    self.cwd=()
                    self.files=['THREE.MIDI','TWO.MID','ROOT.MID','ONE.MID']
                    r[5]=4;r[6]=1;self.walk=None
                else:
                    self.cwd,which=self.choices[(self.starts-1)%len(self.choices)]
                    if not self.cwd:self.files=['ROOT.MID']
                    songs=self.tree[self.cwd] if self.cwd else self.files
                    r[5]=len(songs);r[6]=which;r[7]=2*bool(self.cwd);self.walk=None
            else:raise AssertionError(aux)
            m[0x7000:0x7028]=r;m[0x303]=1
        elif c=='V':
            assert aux==27 and m[0x308]==24
            m[0x7000:0x7018]=b'VU16'+bytes([self.state,self.err,self.slot,self.usb])+self.levels
            m[0x303]=1
        elif c=='M':
            if op==250:assert aux==(94 if self.saa else 93 if self.gaia else 91 if self.multi else 88)
            self.ops.append((op,aux));m[0x7100:0x7106]=b'META'+bytes([op,aux]);m[0x303]=1
        elif c=='P' and self.multi:
            assert aux in ((94,) if self.saa else (84,85,86,87)) and self.state==2
            self.ops.append(('P',aux));self.state=3;self.usb=2
            m[0x7000:0x7008]=b'PLAY'+bytes([3,0,self.slot,2]);m[0x303]=1
        else:
            if c=='X' and self.walk is not None:self.walk=None;self.cancelled+=1
            super().sio()
    def playing(self):
        for _ in range(12):
            if self.state==3:return
            self.tick()
        raise AssertionError('not playing')

for multi in (False,True):
    for pal in (False,True):
        p=Player(multi,pal);p.run('main')
        assert p.get('view')==1 and not p.get('random')
        p.key(40);assert p.get('random')==1
        p.key(10);p.playing()
        if multi:
            assert ('P',86) in p.ops and p.get('count')==4
            assert p.selected_paths[-1]==('THREE.MIDI',)
            assert p.directory_ops[-4:]==[(2,i) for i in range(1,5)]
            for key,title in [(15,'TWO.MID'),(14,'THREE.MIDI'),(14,'ONE.MID'),(15,'THREE.MIDI')]:
                p.key(key);p.playing()
                assert p.starts==1 and p.selected_paths[-1]==(title,)
            p.complete();p.tick();p.playing();assert p.selected_paths[-1]==('TWO.MID',)
            p.key(33);p.key(15);p.key(10);p.playing()
            assert p.starts==1 and p.selected_paths[-1]==('ROOT.MID',)
            p.complete();p.tick();p.playing();assert p.selected_paths[-1]==('ONE.MID',)
            p.complete();p.tick();p.playing();assert p.starts==2
            p.key(40)
            for _ in range(6):p.tick()
            assert not p.get('queued') and not p.get('random') and p.get('phase')==0
            p=Player(True,pal);p.run('main');p.key(40);p.key(10)
            while p.get('phase')!=5:p.tick()
            p.key(33);assert p.cancelled==1 and not p.get('queued')
            p=Player(True,pal,True);p.run('main');p.key(40);p.key(10)
            for _ in range(8):p.tick()
            assert p.get('phase')==0 and not p.selected_paths
            continue
        assert p.selected_paths[-1]==('B','Deep','THREE.MIDI')
        assert (254,14) in p.ops
        for expected in [('A','TWO.MID'),('ROOT.MID',),('A','ONE.MID')]:
            p.complete();p.tick();p.playing();assert p.selected_paths[-1]==expected
        assert not p.get('loop') and p.starts==4
        # Toggle global random OFF during playback: resume local sequential play.
        p.key(40);assert not p.get('random');p.complete();p.tick();p.playing()
        assert p.selected_paths[-1]==('A','TWO.MID') and p.starts==4
        p.complete();p.tick();assert p.get('phase')==0
        p.key(40);p.key(10)
        while p.get('phase')!=5:p.tick()
        p.key(33);assert p.cancelled==1 and p.get('phase')==0
        p.key(10);p.playing();assert p.selected_paths[-1]==('A','TWO.MID')
        p.key(33);p.cpu.stPushWord(0x1fff);p.labels['end']=0x2000;p.m[0x2fc]=28;p.run('end')
        assert (251,0) in p.ops
        p=Player(multi,pal);p.run('main');p.bad_slots={1:3};p.key(40);p.key(10)
        for _ in range(12):
            p.tick()
            if p.get('phase')==4:break
        assert p.get('phase')==4 and p.get('errors')==1
        p.advance(300);p.tick();p.playing()
        assert p.starts==2 and p.selected_paths[-1]==('A','TWO.MID')
        p=Player(multi,pal,True);p.run('main');p.key(40);p.key(10)
        for _ in range(8):p.tick()
        assert p.get('phase')==0 and p.get('state_v')==2 and not p.selected_paths
print('PASS VGAMUSIC and VGAMULTI global random, nested folders, continuous play, sequential restore, cancellation, empty tree and PAL/NTSC')

# Exercise the real 6502 confirmation and transport with CIO stubbed.
for pal in (0,1):
    p=Player(True,pal,gaia=True);p.m[0xe456]=0x60
    p.run('confirm');assert not p.ops
    p.m[0x2fc]=12;p.run('main');assert (250,93) in p.ops
    p.key(40);p.key(10);p.playing()
    p=Player(True,pal,gaia=True);p.m[0xe456]=0x60
    p.cpu.stPushWord(0x1fff);p.labels['end']=0x2000
    p.run('confirm');p.m[0x2fc]=28;p.run('end');assert not p.ops
print('PASS VGAGAIA confirm, cancel, routing and random play')

class OldFirmware(Player):
    def sio(self):
        if self.m[0x302]==ord('M') and self.m[0x30b]==250:
            assert self.m[0x30a]==93
            self.m[0x303]=0x90
        else:super().sio()

p=OldFirmware(True,1,gaia=True);p.m[0xe456]=0x60
p.run('confirm');p.m[0x2fc]=12;p.run('upgrade')
assert not p.ops
print('PASS unsupported GAIA launch cannot fall back to VGAMULTI')

# VGASAA uses one global program. Never send a general device-select call.
for pal in (False,True):
    p=Player(False,pal,saa=True);p.run('main');assert (250,94) in p.ops
    for key,value in [(6,11),(135,0),(7,1),(21,241),(18,1),(18,17),(50,1)]:
        p.key(key);assert (248,value) in p.ops,p.ops[-4:]
    p.key(40);p.key(10);p.playing()
    assert ('P',94) in p.ops and p.get('count')==4
    p.key(7);assert p.get('slot')==1
    p.key(15);p.playing();assert p.selected_paths[-1]==('TWO.MID',)
    p.key(33);p.key(134);assert p.get('slot')==0
    p.cpu.stPushWord(0x1fff);p.labels['end']=0x2000
    p.m[0x2fc]=28;p.run('end');assert (251,0) in p.ops
print('PASS VGASAA launch, stops, preset wrap, solo, source mix, queue and close')
