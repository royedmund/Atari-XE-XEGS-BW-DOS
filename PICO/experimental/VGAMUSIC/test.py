from build import build,DL,BARS,COLS,FONT,CH
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tests'))
import test_jukebox as j
j.build=build

class Player(j.Machine):
    levels=bytes(16)
    def sio(self):
        m=self.m
        op,value=m[0x30b],m[0x30a]
        if m[0x302]==86:
            assert m[0x308:0x30a]==[24,0] and (value,op)==(27,0)
            self.ops.append(('V',27))
            m[0x7000:0x7018]=b'VU16'+bytes([self.state,self.err,self.slot,self.usb])+self.levels
            m[0x303]=1
        elif m[0x302]==77:
            assert op>=250
            self.ops.append((op,value))
            m[0x7100:0x7106]=b'META'+bytes([op,value])
            m[0x303]=1
        else:super().sio()

for pal in (True,False):
    p=Player(2,pal)
    p.run('main')
    assert p.m[0x230:0x232]==[0,DL>>8]
    assert not any(p.m[BARS:BARS+920])
    assert p.m[DL+3:DL+75:3]==[68]*23+[66]
    j.play(p)
    p.levels=bytes([23,22,20,18,16,15,14,13,12,11,9,8,6,4,2,1])
    p.tick()
    assert (254,6) in p.ops
    for i,x in enumerate(COLS):
        for row in range(23):
            k=BARS+40*row+x
            code=150 if row<4 else 21 if row<12 else 20
            cells=[code+6,code,code+9] if i%2 else [code+3,code]
            assert p.m[k:k+len(cells)]==(cells if row>=23-p.levels[i] else [0]*len(cells))
    assert list(p.m[BARS+920:BARS+960])==list(range(40,80))
    for row in range(23):
        for x in range(160):
            code=p.m[BARS+row*40+x//4]
            bits=p.m[FONT+8*(code&127)+2]
            ink=(bits>>(6-2*(x%4)))&3
            assert bool(ink)==(1<=x%10<=7 and row>=23-p.levels[x//10])
    p.levels=bytes(16)
    p.tick()
    assert not any(p.m[BARS:BARS+920])
    p.levels=bytes([23]*16);p.tick()
    p.complete();p.tick();assert not any(p.m[BARS:BARS+920])
    p.tick();p.tick();assert p.slot==2 and p.state==3
    p.tick();p.key(33);assert not any(p.m[BARS:BARS+920])
    p.cpu.stPushWord(0x1fff);p.labels['end']=0x2000;p.m[CH]=28;p.run('end')
    assert (251,0) in p.ops and p.m[0x22f]==34 and p.m[0x2f4]==0xe4
p=Player(0)
p.tree={('TEST',):['A.MID','B.MID']}
p.run('main');p.key(12);j.play(p);assert p.selected_paths[-1]==('TEST','A.MID')
p.key(33);p.key(58);p.tick();assert (253,12) in p.ops
for key,model in zip((31,30,26,24,29),(1,2,3,4,8)):
    p.key(key);assert p.ops[-1]==(255,model)
print('PASS native PAL/NTSC meter display, transitions, folder, drums, profiles and DOS restore')
