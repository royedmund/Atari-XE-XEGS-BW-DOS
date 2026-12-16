"""Mock Atari 6502 execution and exact graph RAM checks; no hardware claim."""
import struct
from test_gaia_diag import CPU as DiagnosticCPU
from build_gaia_view import build,grid_bitmap,envelope_points,BASE,CH,REPLY,BITMAP,STRIDE
class CPU(DiagnosticCPU):
    def __init__(self,fail=False,partial=False,repaired=False,bad_count=False):
        super().__init__(fail,partial=partial,repaired=repaired);self.m=bytearray(65536);self.pc=BASE
        data,self.labels=build();p=2
        while p<len(data):
            ls,le=struct.unpack_from('<HH',data,p);p+=4;n=le-ls+1
            assert le<0xa000, "XEX segment enters BASIC ROM"
            self.m[ls:le+1]=data[p:p+n];p+=n
        self.m[0xa000:0xc000]=bytes([0xab])*8192
        self.m[CH]=255
        for p,v in zip(self.regs,self.saved):self.m[p]=v
        self.cio=[];self.graph_tone=0;self.bad_count=bad_count;self.fail_tone=False;self.slow_repair=False
    def sio(self):
        super().sio()
        if self.fail:return
        if self.op in (6,11):
            if self.m[REPLY+5]==3:
                self.m[REPLY+14:REPLY+16]=bytes([0x92 if self.bad_count else 0x93,0x06])
            if self.slow_repair and self.op==11 and self.polled<300:self.m[REPLY+5]=2
        if self.op in (8,9,10):
            if self.fail_tone and self.m[REPLY+5]==3:self.m[REPLY+5]=4
            self.graph_tone=self.op-7;v=REPLY+10
            self.m[v]=self.graph_tone-1
            self.m[v+0x10:v+0x14]=bytes([32,64,96,80])
            self.m[v+0x17:v+0x1b]=bytes([self.graph_tone*32,48,72,96])
            self.m[v+0x1d]=127
    def step(self):
        op=self.m[self.pc]
        if op==0x20 and self.m[self.pc+1:self.pc+3]==bytes([0x56,0xe4]):
            self.pc+=3;self.cio.append(self.m[0x342]);self.y=1;return
        if op in (0x18,0x98,0xc8,0x0a,0x48,0x68):
            if op in (0x48,0x68):return super().step()
            self.pc+=1
            if op==0x18:self.c=False
            elif op==0x98:self.a=self.f(self.y)
            elif op==0xc8:self.y=self.f(self.y+1)
            elif op==0x0a:self.c=bool(self.a&128);self.a=self.f(self.a<<1)
        elif op in (0x69,0x6d,0xed,0x49,0x0d):
            self.pc+=1;v=self.byte() if op in (0x69,0x49) else self.rd(self.word())
            if op==0x49:self.a=self.f(self.a^v)
            elif op==0x0d:self.a=self.f(self.a|v)
            elif op==0xed:
                r=self.a-v-(not self.c);self.c=r>=0;self.a=self.f(r)
            else:
                r=self.a+v+self.c;self.c=r>255;self.a=self.f(r)
        elif op in (0xae,0xee,0x99):
            self.pc+=1;p=self.word()
            if op==0xae:self.x=self.f(self.rd(p))
            elif op==0xee:self.m[p]=self.f(self.m[p]+1)
            else:self.m[p+self.y]=self.a
        else:super().step()
    def at_key(self):self.run_to('key')

def expected_graph(tone):
    b=bytearray(grid_bitmap())
    def dot(x,y):b[y*STRIDE+x//8]|=128>>(x%8)
    for panel,vals in ((0,(32,64,96,80)),(160,(tone*32,48,72,96))):
        pts=envelope_points(*vals)
        for (x,y),(end,ey) in zip(pts,pts[1:]):
            dx=end-x;dy=abs(ey-y);direction=1 if ey>=y else -1;err=0
            while True:
                dot(panel+x,y)
                if x==end:break
                x+=1;err+=dy
                while err>=dx:err-=dx;y+=direction;dot(panel+x,y)
    return bytes(b)
if __name__=='__main__':
    c=CPU();c.at_key()
    assert 'TEST GAIA' in c.line(1);assert 'TONE 1' in c.line(2) and 'SAW' in c.line(2)
    assert '127' in c.line(3);assert c.m[BITMAP:BITMAP+3840]==expected_graph(1)
    assert 'CACHED 25/25 BLOCKS / 1683 BYTES' in c.line(8)
    assert [x for x in c.commands if x]==[1,6,7,8]
    for k,tone in ((30,2),(26,3),(31,1)):
        c.m[CH]=k;c.step();c.at_key();assert f'TONE {tone}' in c.line(2);assert c.m[BITMAP:BITMAP+3840]==expected_graph(tone)
    assert [x for x in c.commands if x]==[1,6,7,8,9,10,8]
    c.m[CH]=12;c.step();c.at_key()
    assert [x for x in c.commands if x][-4:]==[1,6,7,8]
    c.m[CH]=28;c.run_to();assert c.exited and c.cio==[12,3,11]
    c=CPU(True);c.at_key();assert 'SIO 139' in c.line(8) and 'STATE 255' in c.line(8),c.line(8);assert c.m[BITMAP:BITMAP+3840]==grid_bitmap();c.m[CH]=28;c.run_to();assert c.exited
    c=CPU(repaired=True);c.slow_repair=True;c.at_key()
    assert [x for x in c.commands if x]==[1,6,11,7,8] and c.commands.count(0)>300
    assert c.m[BITMAP:BITMAP+3840]==expected_graph(1)
    for c in (CPU(partial=True),CPU(bad_count=True)):
        c.at_key();assert 'INCOMPLETE PATCH' in c.line(8)
        assert 'TEST GAIA' not in c.line(1) and c.m[BITMAP:BITMAP+3840]==grid_bitmap()
        commands=c.commands[:];c.m[CH]=30;c.step();c.at_key();assert c.commands==commands
        c.partial=False;c.bad_count=False;c.m[CH]=12;c.step();c.at_key()
        assert 'TONE 2' in c.line(2) and c.m[BITMAP:BITMAP+3840]==expected_graph(2)
    c=CPU();c.at_key();c.fail_tone=True;c.m[CH]=30;c.step();c.at_key()
    assert 'GAIA STATE 004' in c.line(8) and 'TEST GAIA' not in c.line(1)
    assert c.m[BITMAP:BITMAP+3840]==grid_bitmap()
    print('PASS GAIA VIEW: full capture, cache-only tone keys, repair >240 polls, refresh, incomplete/invalid cache, exact dual ADSR, error and CIO exit')
