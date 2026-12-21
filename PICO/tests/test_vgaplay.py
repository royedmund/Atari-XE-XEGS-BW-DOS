import test_jukebox as j
from pathlib import Path
from build_jukebox import build, CH
from vgaplay import BARS,DL
j.build=lambda:build(vga=True)

class Player(j.Machine):
    unsupported=False
    def sio(self):
        m=self.m
        if m[0x302]!=77 or m[0x30b]<250:return super().sio()
        op,value=m[0x30b],m[0x30a]
        self.ops.append((op,value))
        assert m[0x304:0x306]==[0,0x71] and m[0x308]==40
        m[0x303]=139 if self.unsupported else 1
        m[0x7100:0x7106]=b'META'+bytes([op,value])

for pal in (True,False):
    p=Player(20,pal)
    p.run('main')
    assert (250,86) in p.ops and (252,0) in p.ops
    p.tick()
    assert (253,4) in p.ops
    p.key(0);p.tick();assert (253,6) in p.ops
    p.key(10);p.tick();p.tick()
    assert p.get('phase')==3
    p.peaks={0:127,9:64,15:1}
    p.tick()
    assert p.m[0x230:0x232]==[0,DL>>8] and (254,6) in p.ops
    for channel in range(16):
        col=BARS+4+channel*2
        for row in range(20):
            pair=p.m[col+40*row:col+40*row+2]
            height={0:20,9:11,15:1}.get(channel,0)
            code=230 if row<4 else 101 if row<12 else 100
            assert pair==([code,code+3] if row>=20-height else [0,0]),(channel,row,pair)
    p.tick();assert p.m[BARS+4]==0
    p.key(33);assert not any(p.m[BARS:BARS+800])
    p.cpu.stPushWord(0x1fff);p.labels['end']=0x2000;p.m[CH]=28;p.run('end')
    assert (251,0) in p.ops and p.m[0x22f]==34
p=Player();p.unsupported=True;p.run('hold')
assert 'RUN VGA8DIAG' in j.row(p,12)
print('PASS VGAPLAY dual display, PAL/NTSC, peak decay and exit')
p=Player(0)
p.tree={('TEST',):['ALPHA.MID','BETA.MID']}
p.run('main')
assert p.get('view')==1
p.key(12);assert p.get('view')==0
j.play(p);p.complete();p.tick();p.tick();p.tick()
assert p.slot==2 and p.get('phase')==3 and (252,1) in p.ops
p.key(15);p.tick();p.tick()
assert p.slot==1 and p.get('phase')==3
p.key(33);p.key(58);p.tick()
assert (253,12) in p.ops
for key,model in zip((31,30,26,24,29),(1,2,3,4,8)):
    p.key(key);assert p.ops[-1]==(255,model)
print('PASS folder, automatic advance, wrap, drums and SC-55')
