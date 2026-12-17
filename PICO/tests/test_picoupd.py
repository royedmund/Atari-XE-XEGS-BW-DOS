"""Execute the generated Atari client with a scripted FWUP, identity and D1."""
import sys,struct,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from py65.devices.mpu6502 import MPU
from build_picoupd import build,BASE,BUF,CH,SCREEN,SIOV,COLDSV,RTC,ATTEMPTS


class Machine:
    def __init__(self):
        data,self.labels=build()
        self.cpu=MPU()
        m=self.m=self.cpu.memory
        data=data[2:]
        while data:
            lo,hi=struct.unpack('<HH',data[:4])
            m[lo:hi+1]=data[4:5+hi-lo]
            data=data[5+hi-lo:]
        assert m[0x2e0:0x2e2]==[BASE&255,BASE>>8]
        m[0x1000:0x1003]=[32,0,BASE>>8];self.cpu.pc=0x1000
        m[0x22f]=34;m[RTC]=250;m[CH]=43
        self.ops=[]
        self.old=[0,6,7];self.new=[0,6,8]
        self.steps=[(4,0),(4,25),(4,25),(4,99),(5,100)]
        self.pre=(2,0);self.enabled=1;self.offline=0;self.boot_error=0
        self.d1_errors=0;self.rollback=False;self.lost=False
        self.corrupt=False;self.changed=False;self.post=False

    def sio(self):
        m=self.m
        c=chr(m[0x302]);aux=m[0x30a]|m[0x30b]<<8
        assert m[0x303]==64 and m[0x301]==1
        assert m[0x300]==(49 if c=='R' else 109)
        assert m[0x304:0x306]==[0,BUF>>8]
        n=m[0x308]|m[0x309]<<8
        assert n==dict(I=8,R=128).get(c,16)
        assert aux==(0xa55a if c in 'GJ' else 1 if c=='R' else 0)
        self.ops.append(c)
        r=bytearray(n);m[0x303]=1
        if c=='I':
            if self.offline:self.offline-=1;m[0x303]=138;return
            v=self.old if self.rollback else self.new
            r[:]=b'MIDI'+bytes(v[:2]+[255,v[2]])
        elif c=='R':
            assert self.post and self.ops[-3:]==['I','H','R']
            if self.d1_errors:self.d1_errors-=1;m[0x303]=144;return
            r[1]=3
        else:
            r[:5]=b'FWUP\x01';r[8:14]=bytes(self.old+self.new);r[14]=self.enabled
            if c=='F':r[5]=1
            elif c=='G':r[5]=4
            elif c=='H' and self.post:
                r[8:11]=bytes(self.new);r[11:14]=bytes(3);r[6]=self.boot_error
            elif c=='H' and 'G' not in self.ops:r[5],r[6]=self.pre
            elif c=='H':
                r[5],r[7]=self.steps.pop(0)
                if self.corrupt:r[0]=0
                if self.changed:r[13]^=1
            elif c=='J':
                self.post=True
                r[5]=5;r[7]=100
                if self.lost:m[0x303]=138;return
            else:raise AssertionError(c)
        m[BUF:BUF+n]=r

    def run(self,target,step_first=False):
        dest=self.labels[target] if isinstance(target,str) else target
        for i in range(300000):
            pc=self.cpu.pc
            if pc==dest and (not step_first or i):return
            if pc in (self.labels['frame_wait'],self.labels['wait']):
                self.m[RTC]=(self.m[RTC]+1)&255
            if pc==SIOV:
                self.sio();self.m[pc]=96
                self.cpu.a=self.cpu.x=self.cpu.y=0xaa
            if pc in (COLDSV,0x1003):raise AssertionError(('unexpected exit',pc,self.ops))
            self.cpu.step()
        raise AssertionError((target,hex(self.cpu.pc),self.ops[-20:]))

    def row(self,n):
        return ''.join(chr(32+(v&127)) for v in self.m[SCREEN+40*n:SCREEN+40*(n+1)])

    def approve(self):
        self.run('confirm')
        assert self.m[CH]==255 and 'G' not in self.ops
        assert '000.006.007' in self.row(4) and '000.006.008' in self.row(5)
        self.m[CH]=43


class UpdaterTests(unittest.TestCase):
    def test_boot(self):
        for lost in (True,False):
            j=Machine();j.lost=lost;j.offline=2;j.d1_errors=1
            j.approve();j.run(COLDSV)
            self.assertEqual(''.join(j.ops),'FHGHHHHHJIIIHRIHR')
            self.assertIn('100%',j.row(9))
            self.assertEqual(j.m[SCREEN+362:SCREEN+388],[68]+[78]*24+[69])
            self.assertEqual(j.m[CH],255)

    def test_cancel(self):
        j=Machine();j.run('confirm');j.m[CH]=28;j.run(0x1003)
        self.assertEqual(j.ops,['F','H'])
        self.assertEqual(j.m[0x22f],34)

    def test_preflight(self):
        for k,v in [('new',[0,6,7]),('new',[0,5,9]),('pre',(3,4)),('enabled',0)]:
            j=Machine();setattr(j,k,v);j.run('wait_esc')
            self.assertEqual(j.ops,['F','H'])

    def test_failed_flash(self):
        for k,v in [('steps',[(5,99)]),('steps',[(4,50),(4,49)]),('steps',[(4,101)]),
                    ('steps',[(6,100)]),('corrupt',True),('changed',True)]:
            j=Machine();setattr(j,k,v);j.approve();j.run('halt')
            self.assertNotIn('J',j.ops)

    def test_recheck_only(self):
        for k,v in [('offline',ATTEMPTS),('rollback',True),('boot_error',10),('d1_errors',ATTEMPTS)]:
            j=Machine();setattr(j,k,v);j.approve();j.run('retry')
            if k!='d1_errors':self.assertNotIn('R',j.ops)
            j.rollback=False;j.boot_error=0;j.m[CH]=40;j.run(COLDSV)
            for cmd in 'FGJ':self.assertEqual(j.ops.count(cmd),1)


if __name__=='__main__':unittest.main()
