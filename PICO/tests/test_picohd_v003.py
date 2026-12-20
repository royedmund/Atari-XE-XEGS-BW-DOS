"""Offline v003 checks. No card access or distribution of images."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from hashlib import sha256
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from picohd_v003 import (apply, build, contents, fresh, inventory, MARK, migrate,
                         pack, split, STARTUP, startup_v3, volume, ImageWriter)
from py65.devices.mpu6502 import MPU


class Install(unittest.TestCase):
    def test_boot_and_upgrade(self):
        parts = split(fresh())
        system = volume(parts[0],0)
        cpu = MPU()
        m = cpu.memory
        m[0x3000:0x3180] = list(parts[0][16:400])
        m[0x30a] = 3
        m[0xe459] = 0x60
        cpu.pc = 0x3006
        def word(i):
            return m[i]+256*m[i+1]
        for _ in range(100000):
            if cpu.pc == 0xe459:
                self.assertEqual(m[0x302],0x52)
                dest = word(0x304)
                sector = system.sector(word(0x30a))
                self.assertEqual(len(sector), word(0x308))
                m[dest:dest+len(sector)] = sector
                m[0x303] = cpu.y = 1
                cpu.p &= 127
            elif not 0x3000 <= cpu.pc < 0x3180:
                break
            cpu.step()
        self.assertEqual(cpu.pc,0x2200)
        self.assertEqual(cpu.pc,word(0x2e0))
        with tempfile.TemporaryDirectory() as td:
            apps = Path(td)/'apps'
            build(apps)
            old = contents(system,[])['STARTUP.BAT']
            w = ImageWriter(system)
            w.add([], 'STARTUP.BAT', old+MARK+STARTUP, overwrite=True)
            parts[0] = apply(parts[0],w,0)
            w = ImageWriter(volume(parts[1],1))
            w.mkdir('TOOLS')
            w.mkdir('OTHER')
            exe = (apps/'REBOOT.XEX').read_bytes()
            w.add([], 'MIDIPICO.XEX', exe)
            w.add(['TOOLS'], 'ICET100.XEX', exe)
            w.add(['TOOLS'], 'ICET100.COM', exe)
            w.mkdir('COMMS')
            w.add(['COMMS'], 'PCSTAT.COM', exe)
            w.add(['COMMS'], 'PCTERM.COM', exe)
            w.add(['COMMS'], 'SSH.COM', exe)
            retired = b'old VGA test fixture'
            w.add(['COMMS'], 'OLDVGA.COM', retired)
            w.add(['OTHER'], 'OLDVGA.COM', retired)
            w.add(['TOOLS'], 'OLDVGA.COM', exe)
            w.add(['TOOLS'], 'MIDIPICO.XEX', exe)
            w.add(['OTHER'], 'NOTES.TXT', b'keep')
            parts[1] = apply(parts[1],w,1)
            for i in (2,3):
                w = ImageWriter(volume(parts[i],i))
                w.add([], 'KEEP.DAT',bytes([i])*513)
                parts[i] = apply(parts[i],w,i)
            with patch('picohd_v003.RETIRED_VGA', {sha256(retired).hexdigest()}):
                new, info = migrate(pack(parts),apps)
            result = split(new)
            self.assertEqual(result[2:],parts[2:])
            self.assertEqual(contents(volume(result[0],0),[])['STARTUP.BAT'],old)
            self.assertEqual(info['startup'],'MAN HELP\n')
            dev = volume(result[1],1)
            self.assertFalse(any(k[-1].endswith('.XEX') for k in inventory(dev)))
            self.assertNotIn('ICET100.COM',contents(dev,['TOOLS']))
            self.assertNotIn('ICET100.COM',contents(dev,['COMMS']))
            self.assertNotIn('PCTERM.COM',contents(dev,['COMMS']))
            self.assertNotIn('PCSTAT.COM',contents(dev,['COMMS']))
            self.assertNotIn('OLDVGA.COM',contents(dev,['COMMS']))
            self.assertEqual(contents(dev,['OTHER'])['OLDVGA.COM'],retired)
            self.assertEqual(contents(dev,['TOOLS'])['OLDVGA.COM'],exe)
            self.assertIn('SSH.COM',contents(dev,['COMMS']))
            self.assertIn('PCSYNC.COM',contents(dev,['COMMS']))
            self.assertIn('TELNET80.COM',contents(dev,['COMMS']))
            self.assertNotIn('RS232.SYS',contents(system,['DOS']))
            for folder,name in [('MUSIC','MIDIPICO'),('TOOLS','REBOOT')]:
                self.assertEqual(contents(dev,[folder])[name+'.COM'],exe)
            self.assertEqual(contents(dev,['OTHER'])['NOTES.TXT'],b'keep')
            self.assertEqual(migrate(new,apps)[0],new)
            self.assertEqual(startup_v3(b'CUSTOM\x9bCD D2:>TOOLS\x9b'),b'CUSTOM\x9b')


if __name__ == '__main__':
    unittest.main()
