from pathlib import Path
import sys
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/'VGAMUSIC'))
sys.path.insert(0,str(base.parent/'tests'))
from build import build,BARS,DL,CH
import test_jukebox as j
j.build=lambda:build(multi=True)

class Player(j.Machine):
    levels=bytes(16)
    selected=0
    def __init__(self,*args):
        super().__init__(*args)
        self.policy=[0]*16
    def sio(self):
        m=self.m
        value,op=m[0x30a],m[0x30b]
        if m[0x302]==86:
            assert m[0x308:0x30a]==[24,0] and (value,op)==(27,0)
            self.ops.append(('V',27))
            m[0x7000:0x7018]=b'VU16'+bytes([self.state,self.err,self.slot,self.usb])+self.levels
            m[0x303]=1
        elif m[0x302]==77:
            assert op>=249
            self.ops.append((op,value))
            if op==250:assert value==87
            if op==249:
                assert self.state!=3 and self.usb!=2
                if value<16:self.selected=value
                elif value<32:
                    c=value&15;assert c!=9
                    self.selected=c;self.policy[c]=(self.policy[c]+1)&3
                    if self.policy[c]==2:
                        for i in range(16):
                            if i!=c and self.policy[i]==2:self.policy[i]=0
                else:
                    assert value==32;self.policy=[0]*16
            m[0x7100:0x7106]=b'META'+bytes([op,value])
            m[0x303]=1
        elif m[0x302]==80:
            assert op==0 and value in range(84,88)
            assert self.state==2 and self.usb in (1,3)
            self.ops.append(('P',value))
            self.state=3;self.usb=2
            m[0x7000:0x7008]=b'PLAY'+bytes([self.state,0,self.slot,self.usb])
            m[0x303]=1
        else:super().sio()

for pal in (True,False):
    p=Player(2,pal);p.run('main')
    assert (250,87) in p.ops and (255,1) in p.ops
    assert p.m[0x230:0x232]==[0,DL>>8]
    p.key(42);assert p.policy[0]==1
    p.key(18);assert p.selected==1
    p.key(42);p.key(42);assert p.policy[1]==2
    p.key(21);p.key(42);assert p.policy[0]==2 and p.policy[1]==0
    p.key(30);p.key(58);p.tick();assert (255,2) in p.ops and (253,12) in p.ops
    j.play(p);assert ('P',87) in p.ops
    p.levels=bytes([23]+[0]*14+[10]);p.tick()
    assert any(p.m[BARS:BARS+920])
    before=list(p.policy)
    for key in (18,21,42,45,31,58):p.key(key)
    assert p.policy==before and p.get('route_mode')==2
    p.complete();p.tick();assert not any(p.m[BARS:BARS+920])
    p.tick();p.tick();assert p.slot==2 and ('P',87) in p.ops
    p.key(33);assert not any(p.m[BARS:BARS+920])
    p.key(45);assert p.policy==[0]*16
    p.key(31);p.key(58);p.tick()
    j.play(p);assert ('P',84) in p.ops
    p.cpu.stPushWord(0x1fff);p.labels['end']=0x2000;p.m[CH]=28;p.run('end')
    assert (251,0) in p.ops and p.m[0x22f]==34 and p.m[0x2f4]==0xe4
print('PASS VGAMULTI native PAL/NTSC controls, route exclusivity, stopped-only edits, 24-byte meter packets, auto advance, mute and exit')
