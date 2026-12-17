"""Mock SIO state transitions and screen rendering; no actual USB/ANTIC."""
import struct
import test_axiom as base
from build_axiom_rec import build, CH
base.base.build=build
class CPU(base.CPU):
    def __init__(self,old=False):
        super().__init__();self.old=old;self.state=0;self.seqops=[]
    def sio(self):
        m=self.m
        if m[0x302]!=0x59:return super().sio()
        assert m[0x300:0x304]==bytes([0x6d,1,0x59,0x40]) and m[0x308:0x30a]==bytes([16,0]) and m[0x30b]==1
        op=m[0x30a];self.seqops.append(op)
        if self.old:m[0x303]=139;return
        if op==6:self.state=1
        elif op==1:self.state=2
        elif op==2:self.state=3
        m[0x303]=1;r=b'AXS!'+bytes([2,self.state])+struct.pack('<HII',3 if self.state else 0,0x1234 if self.state else 0,0x2345 if self.state>=2 else 0)
        dst=m[0x304]|m[0x305]<<8;m[dst:dst+16]=r
if __name__=='__main__':
    c=CPU();c.run_to('loop');assert c.commands==[0,2] and c.seqops==[0]
    c.step();c.run_to('loop');assert 'EMPTY' in c.line(13)
    c.events=[[9,0x90,60,100]];c.m[CH]=40;c.step();c.run_to('loop');assert c.seqops[-2:]==[6,0] and 'RECORD' in c.line(13) and '0003' in c.line(13) and 'NOTE ON' in c.line(7)
    c.m[CH]=33;c.step();c.run_to('loop');assert c.seqops[-2:]==[1,0] and 'READY' in c.line(13) and '00002345' in c.line(14)
    c.m[CH]=10;c.step();c.run_to('loop');assert c.seqops[-2:]==[2,0] and 'PLAYING' in c.line(13)
    c.m[CH]=28;c.step();c.run_to();assert c.exited and c.commands[-1]==2 and [c.m[p] for p in c.regs]==c.saved
    c=CPU(old=True);c.run_to('fatal_wait');assert c.seqops==[0] and c.commands[-1]==2;c.m[CH]=28;c.run_to();assert c.exited
    print('PASS sequencer discovery, R/P/SPACE, live event display, state/count/time, ESC cleanup, old firmware rejection')
