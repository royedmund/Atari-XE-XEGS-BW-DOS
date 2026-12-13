"""Mocked 6502 SIO and file-browser tests; no physical SD/USB."""
import struct
import test_axiom as base
from build_axiom_studio import build,CH,SEQ,FILE
base.base.build=build
class CPU(base.CPU):
    def __init__(self,old=False):
        super().__init__();self.old=old;self.state=2;self.loop=False;self.seqops=[];self.fileops=[];self.files=[f'TAKE{i:04d}.MID' for i in range(1,9)]
    def sio(self):
        m=self.m;cmd=m[0x302];aux=m[0x30a];op=m[0x30b]
        if cmd==0x52:return super().sio()
        m[0x303]=1;dst=m[0x304]|m[0x305]<<8
        if cmd==0x59:
            assert op==1 and m[0x308:0x30a]==bytes([16,0])
            self.seqops.append(aux)
            if self.old:m[0x303]=139;return
            if aux==3:self.loop=not self.loop
            elif aux==6:self.state=1
            elif aux==1:self.state=2
            elif aux==2:self.state=3
            m[dst:dst+16]=b'AXS!'+bytes([2,self.state|(0x80 if self.loop else 0)])+struct.pack('<HII',2,0x1234,0x2345)
        else:
            assert cmd==0x5a and m[0x308:0x30a]==bytes([40,0])
            self.fileops.append((op,aux));r=bytearray(40);r[:4]=b'AXF!'
            if op==0:
                r[5]=len(self.files);r[6]=aux
                if aux:r[8:8+len(self.files[aux-1])]=self.files[aux-1].encode()
            elif op==2:
                self.files.append('TAKE0009.MID');r[8:20]=b'TAKE0009.MID'
            else:r[8:8+len(self.files[aux-1])]=self.files[aux-1].encode()
            m[dst:dst+40]=r
    def step(self):
        op=self.m[self.pc]
        if op in (0x18,0x38):self.pc+=1;self.c=op==0x38
        elif op in (0x69,0xe9):
            self.pc+=1;v=self.byte()
            z=self.a+v+int(self.c) if op==0x69 else self.a-v-int(not self.c)
            self.c=z>=256 if op==0x69 else z>=0;self.a=self.f(z)
        elif op==0xae:self.pc+=1;self.x=self.f(self.m[self.word()])
        elif op==0x8e:self.pc+=1;self.m[self.word()]=self.x
        else:super().step()
def key(c,k,label):
    c.m[CH]=k;c.step();c.run_to(label)
if __name__=='__main__':
    c=CPU();c.run_to('loop');key(c,0,'loop');assert c.loop and 'ON' in c.line(17)
    key(c,8,'bchoose');assert 'TAKE0001.MID' in c.line(3) and 'TAKE0006.MID' in c.line(8)
    key(c,46,'bchoose');assert 'TAKE0007.MID' in c.line(3) and 'TAKE0008.MID' in c.line(4)
    key(c,31,'bask');assert (1,7) not in c.fileops
    key(c,43,'bresultwait');assert (1,7) in c.fileops
    key(c,28,'loop');key(c,62,'bchoose');key(c,31,'bask')
    key(c,35,'bchoose');assert (3,1) not in c.fileops
    key(c,31,'bask');key(c,43,'bresultwait');assert (3,1) in c.fileops
    key(c,12,'bchoose');key(c,35,'bresultwait');assert (2,0) in c.fileops
    key(c,28,'loop');key(c,28,None);assert c.exited and c.commands[-1]==2
    c=CPU(old=True);c.run_to('fatal_wait')
    print('PASS loop status, page navigation, open confirmation, overwrite/cancel, new save, exit, old firmware rejection')
