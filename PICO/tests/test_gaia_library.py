"""Native GAIALIB mocked CIO/SIO; verifies archive bytes and restore safety."""
from test_gaia_edit import CPU as EditCPU
from gaia_library_ui import MAGIC,RECORD_LEN,FILE_NAME

def checksum(data):
    a=b=0
    for v in data:a=(a+v)&255;b=(b+a)&255
    return bytes([a,b])

class CPU(EditCPU):
    def __init__(self,studio=False):
        super().__init__(library=True,studio=studio)
        self.m[0x350]=255;self.disk=None;self.file_mode=None;self.pos=0;self.file_calls=[]
        self.fail_write=False;self.corrupt_write=False
    def step(self):
        op=self.m[self.pc]
        if op==0x7d:
            self.pc+=1;v=self.rd(self.word()+self.x);r=self.a+v+self.c;self.c=r>255;self.a=self.f(r);return
        if op==0x20 and self.m[self.pc+1:self.pc+3]==b'\x56\xe4' and self.x==16:
            self.pc+=3;self.file_cio();return
        super().step()
    def file_cio(self):
        m=self.m;cmd=m[0x352];buf=m[0x354]+256*m[0x355];n=m[0x358]+256*m[0x359]
        self.file_calls.append(cmd);self.y=1
        if cmd==3:
            assert m[buf:buf+len(FILE_NAME)]==FILE_NAME
            mode=m[0x35a];assert mode in (4,8)
            if mode==4 and self.disk is None:self.y=170;return
            self.file_mode=mode;self.pos=0;m[0x350]=1
            if mode==8:self.disk=b''
        elif cmd==12:self.file_mode=None;m[0x350]=255
        elif cmd==11:
            assert self.file_mode==8 and n==RECORD_LEN
            if self.fail_write:self.y=144;return
            self.disk=bytes(m[buf:buf+n])
            if self.corrupt_write:self.disk=self.disk[:-1]+bytes([self.disk[-1]^1])
        elif cmd==7:
            assert self.file_mode==4
            data=self.disk[self.pos:self.pos+n];m[buf:buf+len(data)]=data;self.pos+=len(data)
            if len(data)<n:self.y=136
        else:raise AssertionError(cmd)
    def choose(self,key):self.key(key);self.key(0x2b)

def test_all():
    c=CPU();c.at_key()
    assert 'GAIALIB' in c.line(0) and '0.2' in c.line(0)
    c.key(0x15);c.key(12)
    assert c.disk is None and not c.edits and 'CANCELLED' in c.line(8)
    c.choose(0x15)
    assert 'BACKUP VERIFIED' in c.line(8),c.line(8)
    assert len(c.disk)==RECORD_LEN and c.disk[:4]==MAGIC and c.disk[4:16]==b'TEST GAIA   '
    assert c.disk[-2:]==checksum(c.disk[:-2])
    assert c.file_calls==[3,11,12,3,7,7,12] and not c.edits
    saved=c.disk
    c.key(55);c.key(30);c.key(55);c.key(26);c.key(55)
    events=len(c.edits);c.choose(0x00)
    assert c.tones==c.original and 'TEMP CONTROLS RESTORED' in c.line(8),c.line(8)
    assert len(c.edits)==events+3 and c.disk==saved
    for bad in (saved[:-1],saved+b'x',b'BAD!'+saved[4:],saved[:-1]+bytes([saved[-1]^1])):
        c.disk=bad;events=len(c.edits);c.choose(0x00)
        assert len(c.edits)==events and 'FILE ERROR' in c.line(8)
    # Valid checksum does not bypass patch-name and field bounds checks.
    for off,val in ((4,ord('X')),(16,7),(17,128)):
        bad=bytearray(saved);bad[off]=val;bad[-2:]=checksum(bad[:-2]);c.disk=bytes(bad)
        events=len(c.edits);c.choose(0x00);assert len(c.edits)==events and 'FILE ERROR' in c.line(8)
    c.disk=saved;c.key(55);c.fail_edit=True;c.choose(0x00)
    assert 'EDIT UNCERTAIN' in c.line(8) and not c.m[c.labels['cache']]
    c=CPU();c.at_key();c.corrupt_write=True;c.choose(0x15);assert 'FILE ERROR' in c.line(8)
    c=CPU();c.at_key();c.fail_write=True;c.choose(0x15);assert 'FILE ERROR' in c.line(8) and c.file_mode is None
    c=CPU();c.at_key();c.m[0x350]=1;c.choose(0x15);assert 'FILE ERROR' in c.line(8) and not c.file_calls
    print('PASS GAIALIB: confirm, archive, exact reread, changed-only restore, checksum/bounds/name/length rejection, write failure, edit lockout')
if __name__=='__main__':test_all()
