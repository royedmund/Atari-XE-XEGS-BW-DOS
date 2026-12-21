"""Execute native media apps on py65 with simulated SIO/CIO and verify uploads."""
import sys,struct
from pathlib import Path
from py65.devices.mpu6502 import MPU
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'tools'))
import build_media as b
from pico_media import Canvas,Event,clip_pages,note_number,score,rd6_grid,rd6_voices
b.generate(check=True)
assert note_number('C4')==60 and note_number('Bb3')==58
assert len(Canvas.text(29,79,'A'))==84
assert tuple(note for _,note in rd6_voices())==(36,40,45,50,39,51,46,42)
full,duration,grid=rd6_grid(['X'*16]*8)
assert len(full)==128 and grid==bytes([120])*128 and len(clip_pages(full,duration))==6
assert all(e.status==0x99 for e in full)
empty,_,grid=rd6_grid(['-'*16]*8)
assert len(empty)==128 and all(e.status==0x89 and e.b==0 for e in empty) and grid==bytes(128)
for fn in (lambda:Canvas.text(30,0,'A'),lambda:score('H4:4'),lambda:Canvas.row(479,2,[0]*80)):
    try:fn()
    except ValueError:pass
    else:raise AssertionError('invalid input')
class Machine:
    def __init__(self,name,gfx=True,unsupported=False,fail_write=False):
        self.name=name
        self.cpu=MPU();self.m=self.cpu.memory
        data,self.labels=b.build_clip(name,True);i=2
        while i<len(data):
            start,end=struct.unpack_from('<HH',data,i);i+=4;n=end-start+1
            self.m[start:end+1]=data[i:i+n];i+=n
        self.cpu.pc=self.m[0x2e0]+256*self.m[0x2e1];self.cpu.stPushWord(0x1fff)
        self.m[0xe456]=self.m[0xe459]=0x60
        self.m[0x350]=255;self.m[0xd01f]=7;self.m[0x230:0x232]=[0x42,0x9c]
        self.m[0x2be]=64;self.m[0x22f]=0x22
        self.owned=False;self.video=False;self.state=0;self.usb=1
        self.pages={};self.played=[];self.ops=[];self.text=[];self.key=0
        self.gfx=gfx;self.unsupported=unsupported;self.fail_write=fail_write
    def exchange(self):
        m=self.m;cmd,dr,lo,hi=m[0x302],m[0x303],m[0x30a],m[0x30b]
        assert m[0x300:0x302]==[109,1]
        assert m[0x304]+256*m[0x305]==b.BUF
        self.ops.append((cmd,lo,hi));m[0x303]=1
        if cmd==0x76:
            assert dr==64 and m[0x308]==16
            if self.unsupported:m[0x303]=139;return
            if lo==1:self.owned=True
            if lo==2:
                assert self.owned
                packets=[self.pages[i] for i in range(len(self.pages))]
                assert packets[0][4]==hi
                self.played.append(packets);self.pages={};self.state=3
            if lo==3:self.state=4
            if lo==4:self.owned=False;self.state=0
            m[b.BUF:b.BUF+16]=list(b'MUS1')+[1,self.owned,self.state,self.usb]+[0]*8
        elif cmd==0x77:
            assert dr==128 and m[0x308]==128 and self.owned and not hi
            if self.fail_write:m[0x303]=139;return
            self.pages[lo]=bytes(m[b.BUF:b.BUF+128]);self.state=1
        elif cmd==0x74:
            assert dr==64 and m[0x308]==12 and not hi
            if not self.gfx:m[0x303]=139;return
            if lo==1:self.video=True
            if lo==2:self.video=False
            m[b.BUF:b.BUF+12]=list(b'GFX1')+[1,self.video,128,2,224,1,8,84]
        elif cmd==0x75:
            assert dr==128 and lo in (7,8) and self.video and m[0x308]==84
            self.text.append(bytes(m[b.BUF:b.BUF+84]))
        else:raise AssertionError(hex(cmd))
    def run(self,stop='loop'):
        target=self.labels.get(stop,stop)
        for i in range(1000000):
            if i%128==0:self.m[20]=(self.m[20]+1)&255
            if self.cpu.pc==0xe459:self.exchange()
            if self.cpu.pc==0xe456:
                self.m[0x353]=1
                if self.m[0x352]==7:self.cpu.a=self.key;self.m[b.CH]=255
            self.cpu.step()
            if self.cpu.pc==target:return
        raise AssertionError((self.name,hex(self.cpu.pc),stop))
    def press(self,key):
        self.key=ord(key);self.m[b.CH]=1
        self.run('poll');self.run()
    def exit(self):
        self.m[0xd01f]=5;self.run(0x2000)
        assert not self.owned and not self.video and self.cpu.sp==255
        assert self.m[0x230:0x232]==[0x42,0x9c] and self.m[0x2be]==64 and self.m[0x22f]==0x22

for name in b.NAMES:
    m=Machine(name);m.run()
    assert m.owned and m.video and len(m.text)>5
    if name in ('MIDISONG','MIDISFX'):
        assert any(p[:4]==bytes([6,20,b.BLACK,b.CYAN]) for p in m.text)
        m.m[19]=8
        m.run('poll');m.run()
        assert m.m[m.labels['heartbeat']]==8 and m.video
    m.press('p');assert len(m.played)==1 and m.state==3
    label,events,duration,_=b.presets(name)[0]
    assert m.played[0]==clip_pages(events,duration,generation=1)
    # A busy client does not re-upload or change its bank.
    m.press('N');assert m.m[m.labels['selection']]==0
    m.press('x');assert m.state==4
    m.press('N');assert m.m[m.labels['selection']]==1
    if name=='MIDIDRUM':
        m.press(' ') # first step kick accent -> off
        assert m.m[m.labels['grid']]==0
        # Select the snare on step 2 and edit across the last page boundary.
        m.press('D');m.press('S');m.press(' ')
        assert m.m[m.labels['grid']+9]==55
        # Up from lane 1 twice wraps to lane 7; left twice wraps to step 15.
        m.press('W');m.press('W');m.press('A');m.press('A')
        assert m.m[m.labels['lane']]==7 and m.m[m.labels['step']]==15
        old=m.m[m.labels['grid']+127]
        m.press(' ')
        assert m.m[m.labels['grid']+127]=={0:55,55:92,92:120,120:0}[old]
        # GFX packet rows include each of the eight lanes.
        assert all(any(p[0]+256*p[1]==row*16 and p[2]==16 for p in m.text)
                   for row in range(b.GRID_ROW,b.GRID_ROW+8))
        m.press('l');assert len(m.played)==2
        label,events,duration,_=b.presets(name)[1]
        grid=m.m[m.labels['grid']:m.labels['grid']+128]
        expected=[Event(e.time,0x99 if v else 0x89,e.a,v) for e,v in zip(events,grid)]
        assert m.played[-1]==clip_pages(expected,duration,True,2)
        assert len(m.played[-1])==6 and m.played[-1][0][0]==128
        m.press('X')
        # Voice-check preset audibly cycles through each of the eight real RD-6 keys.
        for _ in range(3):m.press('N')
        label,e,d,_=b.presets(name)[4]
        assert m.m[m.labels['selection']]==4 and label.startswith('VOICE CHECK')
        assert [(x.status,x.a) for x in e if x.b]==[(0x99,n) for n in (36,40,45,50,39,51,46,42)]
        assert all(x.status in (0x89,0x99) and x.a!=38 for x in e)
        m.press('P')
        assert m.played[-1]==clip_pages(e,d,generation=3)
        m.press('X');m.press('N');assert m.m[m.labels['selection']]==0
    elif name=='MIDISYN':
        m.press('8');p=m.played[-1][0]
        assert p[0]==3 and p[11]==89 and p[16]==72 and p[21]==72
    else:
        m.press('L')
        label,e,d,_=b.presets(name)[1]
        assert m.played[-1]==clip_pages(e,d,loop=True,generation=2)
    m.exit()
    print('PASS',name,'native launch, play, stop, selection, edit/audition, VGA and cleanup')
m=Machine('MIDISYN',gfx=False);m.run();assert not m.video
m.press('P');m.exit()
m=Machine('MIDISYN',unsupported=True);m.run('wait_exit');m.exit()
m=Machine('MIDISYN',fail_write=True);m.run()
m.key=ord('P');m.m[b.CH]=1;m.run('wait_exit');m.exit()
print('PASS composite fallback, unsupported firmware and failed upload recovery')

# Exercise the shipping dual-display replacements as well as the legacy demos.
sys.path.insert(0,str(root/'tests'))
from test_dual import test_pair
test_pair()
