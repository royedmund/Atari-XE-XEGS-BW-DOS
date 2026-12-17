"""Mocked AXIOM XEX SIO/6502 tests; not ANTIC or USB emulation."""
import struct
import test_piano as base
from build_axiom import build, CH
base.build=build
class CPU(base.CPU):
    def __init__(self,fail=False):
        super().__init__(fail);self.events=[]
    def sio(self):
        m=self.m;aux=m[0x30a];self.commands.append(aux)
        assert m[0x300:0x304]==bytes([0x6d,1,0x52,0x40])
        assert m[0x308:0x30a]==bytes([64,0]) and m[0x30b]==0
        if self.fail:m[0x303]=139;return
        m[0x303]=1;r=bytearray(64);r[:6]=b'RXM!'+bytes([1,0x29])
        if aux==4:
            r[6]=len(self.events)
            for i,p in enumerate(self.events):r[16+8*i:24+8*i]=struct.pack('<I',100+i)+bytes(p)
        dst=m[0x304]|m[0x305]<<8;m[dst:dst+64]=r
    def step(self):
        if self.m[self.pc]==0x0a:
            self.pc+=1;self.c=bool(self.a&128);self.a=self.f(self.a<<1)
        else:super().step()
if __name__=='__main__':
    c=CPU();c.run_to('loop');assert c.commands==[0,2]
    c.events=[[9,0x90,60,90],[9,0x90,60,0],[11,0xb0,7,80],[11,0xb0,64,127],[14,0xe0,0,64],[12,0xc0,40,0]]
    c.step();c.run_to('loop');assert c.commands[-1]==4
    for row,name in enumerate(['NOTE ON','NOTE OFF','VOLUME','SUSTAIN','BEND','PROGRAM'],7):assert c.line(row)[31:39].strip()==name,c.line(row)
    c.events=[[9,0x99,36,100]];c.step();c.run_to('loop');assert 'NOTE ON' in c.line(7) and not c.line(8)[1:39].strip()
    c.m[CH]=28;c.step();c.run_to();assert c.exited and c.commands[-1]==2 and [c.m[p] for p in c.regs]==c.saved
    c=CPU();c.run_to('loop');c.m[CH]=40;c.step();c.run_to();assert c.exited and c.commands[-1]==2
    c=CPU(fail=True);c.run_to('fatal_wait');c.m[CH]=28;c.run_to();assert c.exited
    print('PASS AXIOM poll, named events, zero velocity, drum note, short batch, ESC/R cleanup, display restoration, old firmware failure')
