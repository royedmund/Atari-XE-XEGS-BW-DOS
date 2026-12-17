"""Instruction-level check using existing MIDIMON mocked 6502, not hardware."""
import struct
from test_midimon import CPU as MonitorCPU
from build_gaia_diag import build, BASE, CH, REPLY
class CPU(MonitorCPU):
    def __init__(self, fail=False, fail_common=False, slow=False,dump=False,partial=False,repaired=False):
        super().__init__(fail=fail)
        self.m=bytearray(65536);self.pc=BASE
        data=build(dump);p=2
        while p<len(data):
            s,e=struct.unpack_from('<HH',data,p);p+=4;n=e-s+1
            self.m[s:e+1]=data[p:p+n];p+=n
        self.m[CH]=255
        for p,v in zip(self.regs,self.saved):self.m[p]=v
        self.op=0;self.polled=0;self.fail_common=fail_common;self.slow=slow;self.dump=dump;self.partial=partial;self.repaired=repaired
    def sio(self):
        m=self.m;op=m[0x30a];self.commands.append(op)
        assert m[0x300:0x304]==bytes([0x6d,1,0x6c,0x40])
        assert m[0x308:0x30a]==bytes([76,0]) and m[0x30b]==0
        if self.fail:m[0x303]=139;return
        m[0x303]=1
        if op:self.op=op;self.polled=0
        r=bytearray(76);r[:5]=b'GSH!\x01';r[5]=2 if op or self.polled<(100 if self.slow and self.op==2 else 1) else (4 if self.fail_common and self.op==2 else 3)
        if not op:self.polled+=1
        r[6]=0x10;r[7]=self.op
        if self.op in (6,11):
            partial=self.partial or (self.repaired and self.op==6)
            if r[5]==3 and partial:r[5]=4
            r[8]=56;r[10]=1 if partial else 25;r[11]=25;r[12]=2;r[13]=1 if partial else 0
            r[14:16]=bytes([0x34,0x12]);r[16:41]=bytes([61]+[62]*3+[129]+[81]*3+[8]+[66]*16);r[41:66]=bytes(range(25))
        elif self.op in (2,7):r[8]=61;r[10:22]=b'TEST GAIA   '
        elif self.op>=3:r[8]=62;r[10]=self.op;r[22]=0x60;r[25]=0x30;r[31]=0x70
        if self.partial and self.op==9 and r[5]==3:r[5]=4
        m[REPLY:REPLY+76]=r
    def step(self):
        op=self.m[self.pc]
        if op==0x38:self.pc+=1;self.c=True
        elif op==0xe9:
            self.pc+=1;v=self.byte();old=self.a;diff=old-v-(not self.c);self.c=diff>=0;self.a=self.f(diff)
        elif op==0xce:
            self.pc+=1;adr=self.word();self.m[adr]=self.f(self.m[adr]-1)
        else:super().step()
    def until(self, text,row=20):
        for _ in range(500000):
            if text in self.line(row):return
            self.step()
        raise AssertionError('timeout')
if __name__=='__main__':
    c=CPU();c.until('READBACK COMPLETE')
    assert c.commands==[1,0,0,2,0,0,3,0,0,4,0,0,5,0,0]
    assert 'DEVICE ID: 10' in c.line(4),c.line(4)
    assert 'TEST GAIA' in c.line(6),c.line(6)
    for i in range(3):
        row=c.line(10+i*2);assert row[9:11]==f'0{i+3}' and row[16:18]=='60' and row[23:25]=='30' and row[29:31]=='70',row
    c.m[CH]=28;c.run_to();assert c.exited and [c.m[p] for p in c.regs]==c.saved
    c=CPU(fail=True);c.until('SIO / GAIA ERROR');assert 'SIO HEX: 8B' in c.line(17) and 'STATE HEX: FF' in c.line(17),c.line(17);c.m[CH]=28;c.run_to();assert c.exited
    c=CPU(fail_common=True);c.until('PARTIAL READ')
    assert c.line(6)[32:38]=='!01/04',c.line(6)
    assert all(c.line(10+2*i)[33:38]=='01/03' for i in range(3))
    c=CPU(slow=True);c.until('READBACK COMPLETE');assert c.commands.count(0)>100
    c=CPU(dump=True);c.until('COMPLETE PATCH CACHED',21)
    assert 'ID: 10' in c.line(2) and 'BLOCKS: 19/19' in c.line(4) and 'MSG: 19' in c.line(4) and 'BAD: 02' in c.line(4),c.line(4)
    assert 'BYTES: 1234' in c.line(5) and 'REASON: 00' in c.line(5)
    assert c.line(7)[2:10]=='00:3D/00' and 'TEST GAIA' in c.line(17)
    assert [x for x in c.commands if x]==[1,6,7,8,9,10]
    c.m[CH]=28;c.run_to();assert c.exited
    c=CPU(dump=True,partial=True);c.until('PARTIAL DUMP',21)
    assert 'REASON: 01' in c.line(5) and c.line(19)[32:38]=='!01/04'
    assert [x for x in c.commands if x]==[1,6,11,7,8,9,10]
    c=CPU(dump=True,repaired=True);c.until('COMPLETE PATCH CACHED',21)
    assert [x for x in c.commands if x]==[1,6,11,7,8,9,10]
    print('PASS GAIADIAG mocked SIO, discovery, 3 tone displays, failure, exit')
