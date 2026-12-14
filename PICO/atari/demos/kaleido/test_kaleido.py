"""Instruction-level test of the generated XEX, not an Atari hardware emulator."""
import struct,random
from build_kaleido import build,BASE,DL,SCREEN,TX,TY
class CPU:
    def __init__(self):
        x,self.labels=build();self.m=bytearray(65536);p=2
        while p<len(x):
            s,e=struct.unpack_from('<HH',x,p);p+=4;n=e-s+1;self.m[s:e+1]=x[p:p+n];p+=n
        self.pc=BASE;self.a=self.x=self.y=0;self.c=self.n=self.z=False;self.stack=[];self.done=False;self.rng=random.Random(1976);self.ticks=0
        self.m[0xd01f]=7;self.m[764]=255
    def f(self,n):n&=255;self.z=n==0;self.n=bool(n&128);return n
    def byte(self):v=self.m[self.pc];self.pc+=1;return v
    def word(self):return self.byte()|self.byte()<<8
    def read(self,p):
        if p==0xd20a:return self.rng.randrange(256)
        if p==20:self.ticks+=1;return self.ticks&255
        return self.m[p]
    def step(self):
        op=self.byte();m=self.m
        if op in (0xa9,0xa2,0xa0):setattr(self,{0xa9:'a',0xa2:'x',0xa0:'y'}[op],self.f(self.byte()))
        elif op in (0xad,0xae,0xac,0xbd,0xb9):
            p=self.word()+(self.x if op==0xbd else self.y if op==0xb9 else 0);setattr(self,{0xae:'x',0xac:'y'}.get(op,'a'),self.f(self.read(p)))
        elif op in (0x8d,0x9d,0x99):m[self.word()+(self.x if op==0x9d else self.y if op==0x99 else 0)]=self.a
        elif op in (0xc9,0xcd):v=self.read(self.word()) if op==0xcd else self.byte();self.c=self.a>=v;self.f(self.a-v)
        elif op in (0x29,0x49,0x0d):v=self.read(self.word()) if op==0x0d else self.byte();self.a=self.f(self.a&v if op==0x29 else self.a^v if op==0x49 else self.a|v)
        elif op in (0x69,0x6d):v=self.read(self.word()) if op==0x6d else self.byte();n=self.a+v+self.c;self.c=n>255;self.a=self.f(n)
        elif op in (0x4a,0x0a):self.c=bool(self.a&(1 if op==0x4a else 128));self.a=self.f(self.a>>1 if op==0x4a else self.a<<1)
        elif op in (0xca,0xe8):self.x=self.f(self.x+(-1 if op==0xca else 1))
        elif op in (0xee,0xce):p=self.word();m[p]=self.f(m[p]+(1 if op==0xee else -1))
        elif op in (0xaa,0xa8):setattr(self,'x' if op==0xaa else 'y',self.f(self.a))
        elif op==0x8a:self.a=self.f(self.x)
        elif op==0x18:self.c=False
        elif op==0xd8:pass
        elif op in (0xf0,0xd0,0xb0,0x90,0x10):
            v=self.byte();v-=256 if v>=128 else 0
            if {0xf0:self.z,0xd0:not self.z,0xb0:self.c,0x90:not self.c,0x10:not self.n}[op]:self.pc+=v
        elif op==0x4c:self.pc=self.word()
        elif op==0x20:v=self.word();self.stack.append(self.pc);self.pc=v
        elif op==0x60:
            if self.stack:self.pc=self.stack.pop()
            else:self.done=True
        else:raise AssertionError((hex(op),hex(self.pc-1)))
    def until(self,target,max_steps=2000000):
        for _ in range(max_steps):
            self.step()
            if self.pc==target or self.done:return
        raise AssertionError('timeout')
    def frame(self):self.until(self.labels['loop'])
    def pixels(self):
        return [[(self.m[SCREEN+y*40+4+x//2]>>(4 if x%2==0 else 0))&15 for x in range(64)] for y in range(64)]
if __name__=='__main__':
    c=CPU();saved={559:0x22,560:0x40,561:0x9c,623:0,77:17};saved.update({i:((i-704)*18)&255 for i in range(704,713)})
    for k,v in saved.items():c.m[k]=v
    c.until(c.labels['loop']);assert c.m[623]==0x80 and c.m[560:562]==bytes([0,0x50]);assert not any(c.m[SCREEN:SCREEN+2560])
    for _ in range(300):c.frame()
    p=c.pixels();assert 0<sum(v!=0 for row in p for v in row)<4096;assert all(p[y][x]==p[y][63-x]==p[63-y][x]==p[x][y] for y in range(64) for x in range(64));assert max(max(row) for row in p)<=8
    assert all(not any(c.m[SCREEN+y*40:SCREEN+y*40+4]+c.m[SCREEN+y*40+36:SCREEN+y*40+40]) for y in range(64))
    c.m[0xd01f]=5;c.frame();old=c.pixels();c.frame();assert c.pixels()==old;c.m[0xd01f]=7;c.frame();c.m[0xd01f]=5;c.frame();assert c.m[c.labels['paused']]==0
    c.m[0xd01f]=7;c.frame();c.m[0xd01f]=3;c.frame();assert sum(v!=0 for row in c.pixels() for v in row)<=16
    c.m[0xd01f]=6;c.until(-1);assert c.done and all(c.m[k]==v for k,v in saved.items())
    # Display list fits one ANTIC 1K boundary; the screen fits one 4K bank.
    assert DL%1024==0 and c.m[DL+579:DL+582]==bytes([0x41,0,0x50])
    print('PASS: 300 animation frames, eight-way pixel symmetry, palette range, black margins, pause/resume, new pattern, display restoration and exit')
