"""Use the real BW-DOS dispatcher and driver. Mock OS CIO and disk lookups."""
import os
import struct
import sys
import unittest
from pathlib import Path

from py65.devices.mpu6502 import MPU
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from build_bw_path import build, STARTUP
from picohd_v003 import fresh, split, inventory, contents, volume


class PathTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path=os.environ.get('BW_IMAGE')
        parts=split(Path(path).read_bytes() if path else fresh())
        cls.boot_partition=parts[0]
        system=volume(parts[0],0)
        cls.dos=contents(system,['DOS'])
        cls.files={'D%d:>'%(idx+1)+'>'.join(key) for idx,part in enumerate(parts[:2])
                   for key,v in inventory(volume(part,idx)).items() if v}
        cls.tools=contents(volume(parts[1],1),['TOOLS']) if path else {}
        if path:
            assert contents(system,[])['STARTUP.BAT']==(
                b'PATH.SYS D1:>DOS;D2:>TOOLS;D2:>MUSIC;D2:>COMMS\x9b'
                b'CLOCK.SYS ON\x9bTIMESYNC\x9bDARK\x9b')
            assert cls.dos['PATH.SYS']==build()
        else:
            cls.files.update(['D2:>TOOLS>DARK.COM','D2:>TOOLS>TIMESYNC.COM',
                              'D2:>MUSIC>JUKEBOX.COM','D2:>COMMS>TELNET.COM'])

    def load(self,data):
        while data:
            if data.startswith(b'\xff\xff'):
                data=data[2:]
            start,end=struct.unpack('<HH',data[:4])
            self.m[start:end+1]=data[4:5+end-start]
            data=data[5+end-start:]

    def setUp(self):
        self.cpu=MPU()
        m=self.m=self.cpu.memory
        self.load(self.dos['XBW15.DOS'])
        self.load(bytes(m[0x2287:0x2d87]+m[0x3200:0x3b0a]))
        m[10:14]=[0x26,7,0xe0,7]
        m[0x2e7:0x2e9]=m[0x744:0x746]
        m[0xe456]=0x60
        m[0x350]=255
        self.opened=[]

    def word(self,p):
        return self.m[p]+256*self.m[p+1]

    def run6502(self,start):
        cpu,m=self.cpu,self.m
        cpu.pc=start
        cpu.sp=255
        cpu.stPushWord(0x5fff)
        for _ in range(60000):
            if cpu.pc in (0x6000,0x726):
                return
            if cpu.pc==0xe456:
                x=cpu.x
                cmd=m[0x342+x]
                p=self.word(0x344+x)
                cpu.y=1
                if cmd in (3,40):
                    name=bytes(m[p:m.index(155,p)]).decode()
                    if cmd==40:
                        return name
                    self.opened.append(name)
                    if name in self.files:
                        m[0x340+x]=3
                    else:
                        cpu.y=170
                elif cmd==12:
                    m[0x340+x]=255
                else:
                    self.assertIn(cmd,(9,11))
                m[0x343+x]=cpu.y
                cpu.p=(cpu.p&127)|(cpu.y&128)
            if cpu.pc==0xe459:
                # Feed a synthetic WF1 time row through the actual SIO request.
                self.assertEqual(m[0x302],0x71)
                p=self.word(0x304)
                row='SYDNEY  2026-12-17  15:30:45'.ljust(40)
                m[p:p+48]=b'WF1\1\0\10\0\0'+bytes(ord(ch)-32 for ch in row)
                m[0x303]=1
                m[0xe459]=0x60
            if _%16==0:
                m[20]=(m[20]+1)&255
            cpu.step()
        self.fail('timeout at %04X'%cpu.pc)

    def command(self,line):
        self.m[0x765:0x7a6]=(line.encode()+b'\x9b').ljust(65,b' ')
        self.m[0x730]=0
        return self.run6502(0xd2c)

    def install(self,line=STARTUP[0]):
        self.command(line)
        self.load(build())
        self.run6502(self.word(0x2e0))

    def test_boot_sectors(self):
        cpu=MPU()
        m=cpu.memory
        system=volume(self.boot_partition,0)
        m[0x3000:0x3180]=self.boot_partition[16:400]
        m[0x30a]=3
        m[0xe459]=0x60
        cpu.pc=0x3006
        def word(p):
            return m[p]+256*m[p+1]
        for _ in range(100000):
            if cpu.pc==0xe459:
                self.assertEqual(m[0x302],0x52)
                sector=system.sector(word(0x30a))
                self.assertEqual(len(sector),word(0x308))
                addr=word(0x304)
                m[addr:addr+len(sector)]=sector
                m[0x303]=cpu.y=1
                cpu.p &= 127
            elif not 0x3000<=cpu.pc<0x3180:
                break
            cpu.step()
        self.assertEqual(cpu.pc,0x2200)
        self.assertEqual(word(0x2e0),0x2200)
        for start,end in [(0x2200,0x2d87),(0x3200,0x3b0a)]:
            self.assertEqual(m[start:end],self.m[start:end])

    def test_lookup(self):
        self.install()
        self.assertEqual(self.word(0xd9c),0x1f0e)
        self.assertEqual(self.word(0x2e7),0x2100)
        self.assertEqual(self.command('CLOCK.SYS ON'),'D1:>DOS>CLOCK.SYS')
        self.assertEqual(self.m[0x730],9)
        self.load(self.dos['CLOCK.SYS'])
        self.run6502(0x3000)
        self.assertEqual(self.word(0x2e7),0x21d4)
        if self.tools:
            for name in ('TIMESYNC','DARK'):
                self.assertEqual(self.command(name),'D2:>TOOLS>'+name+'.COM')
                self.load(self.tools[name+'.COM'])
                self.run6502(self.word(0x2e0))
            self.assertEqual(self.m[0x733:0x739],[17,12,26,15,30,45])
            self.assertEqual([self.m[p] for p in (709,710,712)],[12,0,0])
        for cmd,folder in [('TIMESYNC','TOOLS'),('DARK','TOOLS'),
                           ('JUKEBOX','MUSIC'),('TELNET','COMMS')]:
            self.assertEqual(self.command(cmd),'D2:>'+folder+'>'+cmd+'.COM')
        self.assertEqual(self.command('MAN HELP'),'D1:>DOS>MAN.COM')
        self.assertEqual(self.m[0x730],3)
        self.assertEqual(self.command('UNKNOWN'),'D1:UNKNOWN.COM')
        self.opened.clear()
        self.assertEqual(self.command('D2:>MUSIC>JUKEBOX'),'D2:>MUSIC>JUKEBOX.COM')
        self.assertEqual(self.command('D2:DARK'),'D2:DARK.COM')
        self.assertFalse(self.opened)
        self.run6502(self.word(0xc))
        self.assertEqual(self.word(0x2e7),0x21d4)
        self.assertEqual(self.command('DARK'),'D2:>TOOLS>DARK.COM')

    def test_guard(self):
        self.install('PATH.SYS D2:>TOOLONGNAME')
        self.assertEqual(self.word(0xd9c),0xa3d)
        self.m[0x705]=0x14
        self.install()
        self.assertEqual(self.word(0xd9c),0xa3d)

    def test_priority(self):
        self.files=self.files|{'D2:>MUSIC>DARK.COM'}
        self.install('PATH.SYS D2:>MUSIC;D2:>TOOLS')
        self.assertEqual(self.command('DARK'),'D2:>MUSIC>DARK.COM')
        self.assertEqual(self.opened,['D2:>MUSIC>DARK.COM'])


if __name__=='__main__':
    unittest.main()
