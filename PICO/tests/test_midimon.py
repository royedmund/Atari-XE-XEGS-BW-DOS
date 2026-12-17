"""Mocked 6502/OS SIO checks; not ANTIC, USB or DOS emulation."""
import sys,struct
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from build_midimon import build,BASE,SCREEN,CH,RTC
class CPU:
    def __init__(self,fail=False):
        data,self.labels=build();self.m=bytearray(65536);self.pc=BASE;p=2
        while p<len(data):
            s,e=struct.unpack_from('<HH',data,p);p+=4;n=e-s+1;self.m[s:e+1]=data[p:p+n];p+=n
        self.a=self.x=self.y=0;self.z=self.c=False;self.stack=[];self.commands=[];self.exited=False;self.fail=fail;self.short=False
        self.m[CH]=255;self.m[0x22f:0x232]=b'\x22\x80\x9b';self.m[0x2f3:0x2f5]=b'\x02\xe0'
        self.regs=[0x22f,0x230,0x231,0x2f3,0x2f4,0x2c5,0x2c6,0x2c8];self.saved=[self.m[p] for p in self.regs]
    def f(self,v):v&=255;self.z=v==0;return v
    def byte(self):v=self.m[self.pc];self.pc+=1;return v
    def word(self):return self.byte()|self.byte()<<8
    def rd(self,k):
        if k==RTC:self.m[k]=(self.m[k]+1)&255
        return self.m[k]
    def sio(self):
        m=self.m;aux=m[0x30a];self.commands.append(aux)
        assert m[0x300:0x304]==b'\x6d\x01\x52\x40' and m[0x308:0x30a]==b'\x40\0' and m[0x30b]==0
        if self.fail:m[0x303]=139;return
        m[0x303]=1;r=bytearray(64);r[:6]=b'RXM!\x01\x09'
        if aux==1:
            r[6]=1 if self.short else 2;r[7]=3;r[8:12]=struct.pack('<I',0x1234);r[12:16]=struct.pack('<I',0x5678)
            r[16:24]=bytes.fromhex('78 56 34 12 09 90 3c 64');r[24:32]=bytes.fromhex('79 56 34 12 08 80 3c 00')
        dst=m[0x304]|m[0x305]<<8;m[dst:dst+64]=r;self.a=0x91;self.x=0x77;self.y=1
    def step(self):
        op=self.byte();m=self.m
        if op in (0xa9,0xa2,0xa0):setattr(self,{0xa9:'a',0xa2:'x',0xa0:'y'}[op],self.f(self.byte()))
        elif op==0xad:self.a=self.f(self.rd(self.word()))
        elif op in (0xbd,0xb9):self.a=self.f(self.rd(self.word()+(self.x if op==0xbd else self.y)))
        elif op in (0x8d,0x9d):m[self.word()+(self.x if op==0x9d else 0)]=self.a
        elif op in (0xc9,0xe0,0xcd):
            v=self.rd(self.word()) if op==0xcd else self.byte();a=self.x if op==0xe0 else self.a;self.c=a>=v;self.f(a-v)
        elif op==0x29:self.a=self.f(self.a&self.byte())
        elif op==0x4a:self.c=bool(self.a&1);self.a=self.f(self.a>>1)
        elif op==0xe8:self.x=self.f(self.x+1)
        elif op==0x8a:self.a=self.f(self.x)
        elif op==0xaa:self.x=self.f(self.a)
        elif op==0xa8:self.y=self.f(self.a)
        elif op==0x48:self.stack.append(('a',self.a))
        elif op==0x68:t,v=self.stack.pop();assert t=='a';self.a=self.f(v)
        elif op==0xd8:pass
        elif op in (0xf0,0xd0,0xb0,0x90):
            d=self.byte();d-=256 if d>=128 else 0
            if {0xf0:self.z,0xd0:not self.z,0xb0:self.c,0x90:not self.c}[op]:self.pc+=d
        elif op==0x4c:self.pc=self.word()
        elif op==0x20:
            v=self.word()
            if v==0xe459:self.sio()
            else:self.stack.append(('pc',self.pc));self.pc=v
        elif op==0x60:
            if not self.stack:self.exited=True
            else:t,v=self.stack.pop();assert t=='pc';self.pc=v
        else:raise AssertionError((hex(op),hex(self.pc-1)))
    def run_to(self,label=None):
        for _ in range(100000):
            if self.exited or (label and self.pc==self.labels[label]):return
            self.step()
        raise AssertionError('timeout')
    def line(self,row):return ''.join(chr(x+32) for x in self.m[SCREEN+row*40:SCREEN+(row+1)*40])
if __name__=='__main__':
    c=CPU();c.run_to('loop');assert c.commands==[0,2];assert c.m[0x2c5]==0x9e and c.m[0x2c6]==0x82 and c.m[0x2c8]==0x82;c.step();c.run_to('loop');assert c.commands[-1]==1
    assert 'FLAGS: 09   QUEUE: 03   COUNT: 02' in c.line(3),c.line(3)
    assert 'DROPPED: 00001234   BAD: 00005678' in c.line(4),c.line(4)
    assert '12345678        09 90 3C 64' in c.line(7),c.line(7)
    assert '12345679        08 80 3C 00' in c.line(8),c.line(8)
    assert c.m[SCREEN+7*40+32:SCREEN+7*40+39]==bytes([80]*6+[0])
    assert not any(c.m[SCREEN+8*40+32:SCREEN+8*40+39])
    c.short=True;c.step();c.run_to('loop');assert not c.line(8)[1:39].strip()
    c.m[CH]=40;c.step();c.run_to('loop');assert c.commands[-2:]==[2,1]
    c.m[CH]=28;c.step();c.run_to();assert c.exited and c.commands[-1]==2 and [c.m[p] for p in c.regs]==c.saved
    c=CPU(fail=True);c.run_to('fatal_wait');assert 'RX PROTOCOL/SIO ERROR' in c.line(21);c.m[CH]=28;c.run_to();assert c.exited
    print('PASS discovery, polling, timestamp/raw packet display, counters, short batch, discard, exit/display restore, old firmware failure')
