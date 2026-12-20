"""Execute native media apps on py65 with simulated SIO/CIO and verify uploads."""
import sys,struct
from pathlib import Path
from py65.devices.mpu6502 import MPU
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'tools'))
import build_media as b
from pico_media import Canvas,clip_pages,note_number,score
b.generate(check=True)
assert note_number('C4')==60 and note_number('Bb3')==58
assert len(Canvas.text(29,79,'A'))==84
for fn in (lambda:Canvas.text(30,0,'A'),lambda:score('H4:4'),lambda:Canvas.row(479,2,[0]*80)):
    try:fn()
    except ValueError:pass
    else:raise AssertionError('invalid input')
class Machine:
    def __init__(self,name,gfx=True,unsupported=False,fail_write=False):
        self.name=name
        self.cpu=MPU();self.m=self.cpu.memory
        data,self.labels=b.build(name,True);i=2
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
        m.press('D');m.press('S');m.press(' ')
        assert m.m[m.labels['grid']+5]==55
        m.press('l');assert len(m.played)==2
        assert m.played[-1][0][1]==1 and m.played[-1][0][12]==0
        assert m.played[-1][0][12+40+5]==55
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
