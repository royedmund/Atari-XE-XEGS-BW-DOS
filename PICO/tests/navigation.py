from pathlib import Path
import sys,struct
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from py65.devices.mpu6502 import MPU
import build_piano_tutor as piano,build_song_tutor as song,build_chord_tutor as chord
import build_gaia_view as gaia, build_axiom_studio as ax, pico_ui as ui

def check(result,start,prev,nxt,extra=()):
    data,labels=result
    cases=[(14,prev),(142,prev),(15,nxt),(143,nxt),*extra]
    for key,target in cases:
        m=MPU();i=2
        while i<len(data):
            a,b=struct.unpack_from('<HH',data,i);i+=4
            m.memory[a:b+1]=data[i:i+b-a+1];i+=b-a+1
        m.pc=labels[start];m.memory[0x2fc]=key;m.a=key
        for step in range(300):
            if m.pc==labels[target]:break
            assert m.pc not in (0xe459,0xe456)
            m.step()
        else:raise AssertionError((start,key,target,hex(m.pc)))
    print('PASS',start,prev,nxt,len(cases))

for app in (piano,song,chord):check(app.build(),'main','prev','next')
for flags in ({'edit':True},{'library':True},{'studio':True}):
    check(gaia.build(**flags),'key','prev_field','next_field',[(54,'decrease'),(55,'increase'),(134,'decrease'),(135,'increase')])
check(ax.build(),'bnotexit','bpageup','bpagedown')
assert all(v&128 for v in ui.title('NAVIGATION','1.0'))
assert ui.options('- PREV = NEXT')[0]&128 and ui.options('- PREV = NEXT')[7]&128
