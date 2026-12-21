"""Execute both XEX files using py65, OS traps and deterministic SIO peripherals."""
import struct,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from py65.devices.mpu6502 import MPU
from test_gaia_library import CPU
import build_media as media

class Bench:
    def __init__(self,name):
        self.gaia=CPU()
        m=self.gaia.m=bytearray(65536)
        self.c=MPU(memory=m)
        self.m=m
        data,self.sym=media.build(name,True)
        self.drum=name=='MIDIDRUM'
        self.rows={}
        self.pages={}
        self.video=self.owner=self.state=self.pos=0
        self.file=None
        p=2
        while p<len(data):
            s,e=struct.unpack_from('<HH',data,p);p+=4
            assert s<=e<0xa000
            m[s:e+1]=data[p:p+e-s+1];p+=e-s+1
        assert p==len(data)
        m[0xd01f]=7;m[0x350]=m[0x360]=255
        self.c.pc=self.word(0x2e0)
        self.c.stPushWord(0x1233)
    def word(self,p):return self.m[p]+256*self.m[p+1]
    def sio(self):
        m=self.m
        cmd=m[0x302];op=m[0x30a];p=self.word(0x304)
        if cmd!=0x6c:m[0x303]=1
        if cmd==0x6c:
            self.video=0
            self.gaia.sio()
            if op==14:m[p+11:p+13]=bytes([7,39])
        elif cmd==0x74:
            if op:self.video=int(op==1)
            m[p:p+12]=b'GFX1\1'+bytes([self.video,128,2,224,1,8,84])
        elif cmd==0x75:
            assert self.video and op==8 and m[p]<30
            assert all(32<=i<=126 for i in m[p+4:p+84]),m[p:p+84]
            self.rows[m[p]]=m[p+4:p+84].decode()
        elif cmd==0x76:
            if op==1:self.owner=1;self.state=0
            if op==2:
                assert len(self.pages)==6 and m[0x30b]==self.pages[0][4]
                self.state=3;self.pos=8
            if op==3:self.state=4
            if op==4:self.owner=0
            m[p:p+16]=b'MUS1\1'+bytes([self.owner,self.state,1,128,63,self.pos,0,0,0,0,0])
        elif cmd==0x77:
            assert self.owner and self.state!=3
            self.pages[op]=bytes(m[p:p+128])
        else:raise AssertionError(cmd)
    def run(self,to=None):
        c=self.c;m=self.m
        target=self.sym[to or ('loop' if self.drum else 'waitkey')] if to!='quit' else 0x1234
        for i in range(500000):
            if i and c.pc==target:return
            if i%90==0:m[20]=(m[20]+1)%256
            if c.pc in (0xe459,0xe456):
                if c.pc==0xe459:self.sio()
                elif c.x in (16,32) and self.drum:
                    base=0x340+c.x
                    cmd=m[base+2];p=self.word(base+4);m[base+3]=1
                    if cmd==3:assert m[base]==255;m[base]=1
                    if cmd==12:m[base]=255
                    if cmd==7 and c.x==16:c.a=self.atascii;m[0x2fc]=255
                    if cmd==11:self.file=m[p:p+136]
                    if cmd==7 and c.x==32:m[p:p+136]=self.file
                elif c.x==16:self.gaia.file_cio();m[0x353]=self.gaia.y
                c.y=self.gaia.y if c.pc==0xe456 and c.x==16 and not self.drum else 1;c.pc=c.stPopWord()+1
            else:c.step()
        raise AssertionError((hex(c.pc),self.rows))
    def key(self,k,to=None):
        # CH is a physical scan code, not CIO's translated ATASCII byte.
        self.atascii=ord(k) if isinstance(k,str) else k
        if self.drum:
            self.m[0x2fc]={'-':14,'=':15,'+':6,'*':7,28:142,29:143,30:134,31:135,
                           'G':61,'<':54,'>':55,0x4f:0x4f,0x47:0x47}.get(k,0)
        else:self.m[0x2fc]=self.atascii
        self.run(to)
    def val(self,name):return self.m[self.sym[name]]

def test_pair():
    s=Bench('MIDISYN');s.run()
    assert 'TEST GAIA' in s.rows[2] and '064' in s.rows[7],s.rows
    s.key(30);s.key(55)
    assert s.gaia.edits==[(1,12,65)] and '065' in s.rows[7]
    s.key(11);assert '064' in s.rows[7]
    s.key(15);assert '>' in s.rows[8]
    s.key(5);assert s.m[0x230]==128
    s.key(21);assert 'OVERWRITE' in s.rows[20]
    s.key(43);assert len(s.gaia.disk)==57
    s.key(55);s.key(0);s.key(43);assert '056' in s.rows[8],(s.rows[8],s.rows[20],s.gaia.edits[-2:],s.gaia.file_calls)
    s.key(28,'quit');assert not s.video
    d=Bench('MIDIDRUM');d.run()
    assert 'KICK' in d.rows[6] and '[*]' in d.rows[6],d.rows
    d.m[19]=8;d.m[20]=(d.val('tick')+8)&255;d.run()
    assert d.val('heartbeat')==8 and d.video
    tempo=d.val('tempo')
    for keys in ('-=+*', (28,29,30,31), 'wsad', 'WSAD'):
        for key,cell in zip(keys, ((7,0),(0,0),(0,15),(0,0))):
            d.key(key)
            assert (d.val('lane'),d.val('step'))==cell and d.val('tempo')==tempo
            assert '[' in d.rows[6+2*cell[0]]
    d.key('<');assert d.val('tempo')==tempo-1
    d.key('>');assert d.val('tempo')==tempo
    d.key(0x4f);assert d.val('tempo')==tempo+1 and d.val('lane')==0
    d.key(0x47);assert d.val('step')==0 and d.val('tempo')==tempo+1
    d.key('<');assert d.val('tempo')==tempo
    d.key('D');d.key(' ');d.key('L')
    assert d.pages[0][52]==55 and d.pages[0][1]==1
    assert d.m[0x8000+15*40+1]==128 and 'v' in d.rows[5]
    d.key('X');d.key('>');d.key('G');d.key('P')
    assert d.pages[0][2:4]==struct.pack('<H',1920)
    assert d.pages[0][48:50]==struct.pack('<H',134)
    d.key('X');d.key('B','confirm');d.key('Y');assert len(d.file)==136
    d.key('C','confirm');d.key('Y');assert d.val('grid')==0
    d.key('R','confirm');d.key('Y');assert d.val('grid')==120
    d.key('M');d.key('P');assert d.pages[0][10]==0x89
    d.key('X');d.key('M');d.key('T');d.key('P');assert d.pages[0][12]==120 and d.pages[0][47]==0
    d.key('X');d.key('F')
    for i in range(5):
        assert d.val('sel')==i and d.state==3
        expected=media.presets('MIDIDRUM')[i]
        assert [d.pages[k] for k in range(6)]==media.clip_pages(expected[1],expected[2],generation=d.val('gen'))
        d.state=4;d.m[20]=(d.val('tick')+1)&255;d.run()
    d.key(27,'quit');assert not d.video and not d.owner
    print('PASS both XEX programs, GAIA edit/undo/backup, RD-6 loop, tempo, swing, meters, save/load, chain and exit')
if __name__=='__main__':test_pair()
