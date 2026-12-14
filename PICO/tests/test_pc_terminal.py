"""Execute the actual 6502 terminal client against mocked Atari OS CIO/SIO."""
import pathlib,sys,struct,unittest
root=pathlib.Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/"atari/bwtools/pcserial"),str(root/"atari/bwtools/transfer")]
from build_pcterm import build,BASE
from test_transfer import CPU
class TerminalCPU(CPU):
    def __init__(self,keys=(0x9b,0x7e,65),incoming=b"Hello\r\nWorld\n",fault=False,busy=False):
        data=build();self.m=bytearray(65536);self.pc=BASE;p=2
        while p<len(data):
            s,e=struct.unpack_from("<HH",data,p);p+=4;n=e-s+1
            self.m[s:e+1]=data[p:p+n];p+=n
        self.a=self.x=self.y=0;self.z=self.n=self.c=False;self.stack=[];self.exited=False
        self.m[0x350]=255 if not busy else 1;self.m[0xd01f]=7
        self.keys=list(keys);self.incoming=incoming;self.fault=fault
        self.m[0x2fc]=0 if self.keys else 255
        self.screen=bytearray();self.sent=[];self.state=0;self.commands=[]
    def step(self):
        op=self.m[self.pc]
        if op in (0x18,0x38):
            self.pc+=1;self.c=op==0x38
        else:super().step()
    def cio(self):
        m=self.m;x=0x340+self.x;cmd=m[x+2];n=self.get(x+8);buf=self.get(x+4)
        if self.x==0:
            assert cmd==11
            self.screen.extend(m[buf:buf+n] if n else bytes([self.a]))
        else:
            assert self.x==0x10
            if cmd==3:m[x]=1
            elif cmd==12:m[x]=255
            elif cmd==7:
                self.a=self.keys.pop(0)
                m[0x2fc]=0 if self.keys else 255
            else:raise AssertionError(cmd)
        self.x=0x77;self.y=self.f(1);m[x+3]=1
    def sio(self):
        m=self.m;cmd=m[0x302];aux=m[0x30a];n=self.get(0x308);buf=self.get(0x304)
        assert m[0x300:0x302]==b"\x6d\x01" and m[0x30b]==0x54 and m[0x303]==64
        self.commands.append((cmd,aux))
        if cmd==0x69:
            assert n==8
            if aux==1:self.state=1
            elif aux==3:self.state=2
            elif aux!=0:raise AssertionError(aux)
        elif cmd==0x6a:
            assert n==8 and self.state==1
            self.sent.append(aux)
        elif cmd==0x6b:
            assert n==68 and self.state==1 and aux==0
            data=self.incoming[:64];self.incoming=self.incoming[64:]
            out=b"T\x01"+bytes([len(data),int(self.fault)])+data.ljust(64,b"\0")
            if not self.keys and not self.incoming:m[0xd01f]=5
        else:raise AssertionError(cmd)
        if cmd!=0x6b:out=b"TRM!\x01"+bytes([self.state,0,1])
        m[buf:buf+n]=out;m[0x303]=1;self.y=self.f(1);self.x=0x77;self.a=0x91
class Tests(unittest.TestCase):
    def test_text_and_key_mapping(self):
        c=TerminalCPU().run()
        self.assertEqual(c.sent,[13,8,65]);self.assertEqual(c.state,2)
        self.assertIn(b"Hello\x9bWorld\x9b",c.screen)
        self.assertIn(b"CLOSED.",c.screen);self.assertEqual(c.m[0x350],255)
    def test_fault_closes(self):
        c=TerminalCPU(keys=(),fault=True).run()
        self.assertIn(b"SERIAL ERROR",c.screen);self.assertEqual(c.state,2)
    def test_busy_does_not_open(self):
        c=TerminalCPU(busy=True).run()
        self.assertEqual(c.commands,[]);self.assertEqual(c.m[0x350],1)
if __name__=="__main__":unittest.main()
