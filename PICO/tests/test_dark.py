"""Run DARK twice with a freshly loaded COM each time, as BW-DOS would."""
from pathlib import Path
import sys
import unittest
from py65.devices.mpu6502 import MPU

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import build_dark as d
from build_atari_suite import xex


class Dark(unittest.TestCase):
    def setup_screen(self, screen):
        self.cpu=MPU()
        m=self.cpu.memory
        dl=screen-32
        m[dl:screen]=[112]*3+[66,screen&255,screen>>8]+[2]*23+[65,dl&255,dl>>8]
        for p,word in [(d.SDLSTL,dl),(88,screen),(d.MEMTOP,dl-1),(0x2e7,0x2100)]:
            m[p:p+2]=word.to_bytes(2,'little')
        m[screen:screen+960]=[i%256 for i in range(960)]
        m[0x2c4:0x2c9]=[40,202,148,34,42]
        m[d.CHBAS]=224
        m[203:207]=[12,34,56,78]
        return m

    def run_command(self):
        data=d.build()
        xex(data)
        m=self.cpu.memory
        m[d.BASE:d.BASE+len(data)-12]=data[6:-6]
        self.cpu.pc=int.from_bytes(data[-2:],'little')
        self.cpu.stPushWord(0x1fff)
        for i in range(15000):
            self.cpu.step()
            if self.cpu.pc==0x2000:return
        self.fail('Failed to return to DOS')

    def test_toggle(self):
        for screen in (0xbc40,0x9c40):
            m=self.setup_screen(screen)
            old=m.copy()
            self.run_command()
            self.assertEqual(m[screen-29],0x44)
            self.assertEqual(m[screen-26:screen-3],[4]*23)
            self.assertEqual(m[screen:screen+960],old[screen:screen+960])
            self.assertEqual(m[203:207],old[203:207])
            self.assertEqual(m[0x2c6],0)
            self.assertEqual(m[0x2c8],0)
            self.assertEqual(m[0x2c4],0xbc)
            base=screen-0x440
            self.assertEqual(m[d.CHBAS]*256,base)
            self.assertEqual(m[d.MEMTOP]+256*m[d.MEMTOP+1],base-1)
            self.assertEqual(m[base:base+8],[255]*8)
            self.assertEqual(m[base:base+512],list(d.font()[:512]))
            self.assertEqual(m[base+768:base+1024],list(d.font()[768:]))
            self.run_command()
            self.assertEqual(m[screen-32:screen+960],old[screen-32:screen+960])
            for addr in d.REGS:self.assertEqual(m[addr],old[addr])

    def test_nonstandard_screen_or_reserved_ram(self):
        for addr in (0xbc23,0xbc29,0xbc3d,d.MEMTOP,0x2e8):
            m=self.setup_screen(0xbc40)
            m[addr]=0xb8
            before=m.copy()
            self.run_command()
            self.assertEqual(m[0xb800:0xc000],before[0xb800:0xc000])
            self.assertEqual(m[0x200:0x2e0],before[0x200:0x2e0])

if __name__=='__main__':
    unittest.main()
