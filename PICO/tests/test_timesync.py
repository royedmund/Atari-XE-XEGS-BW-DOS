"""Exercise the generated command with mock SIO and real or stub clock vectors."""
import os
from pathlib import Path
import sys
import unittest
from py65.devices.mpu6502 import MPU

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import build_timesync as t
from asm6502 import ASM
import pico_protocol as api
from build_atari_suite import xex


class Sync(unittest.TestCase):
    def execute(self, stamp='2026-12-17  15:04:59', driver=True, error=False, dos=True, mode='command', fail_at=None):
        cpu = MPU()
        m = cpu.memory
        data = t.build()
        xex(data)
        m[t.BASE:t.BASE+len(data)-12] = data[6:-6]
        cpu.pc = int.from_bytes(data[-2:], 'little')
        buf = t.BUF
        if mode == 'native':
            buf = 0x61e3
            a = ASM(0x4243)
            api.bind(a,buf,48,'timesync')
            code = a.finish()
            m[a.base:a.base+len(code)] = code
            cpu.pc = a.base
        if mode == 'basic':
            base = 0x4500
            buf = base+1024
            code = bytearray()
            for line in api.basic().splitlines():
                no = int(line.split()[0])
                if no < 20000:
                    continue
                values = list(map(int,line.split(' DATA ')[1].split(',')))
                if no < 22000:
                    code.extend(values)
                else:
                    for off in values:
                        code[off] += (base>>8)-16
            self.assertEqual(bytes(code),api.basic_clock(base))
            m[base:base+len(code)] = code
            cpu.pc = base
        cpu.stPushWord(0x1fff)
        if mode == 'basic':
            cpu.stPush(0)
        if dos:
            m[0x700:0x70a] = b'S2\0BW\x15\x5f\x33\x12\x33'
        if driver == 'real':
            from picohd_manager import Image
            clock = Image(os.environ['BW_IMAGE']).read(0,['DOS'],'CLOCK.SYS')
            assert clock[:4] == b'\xff\xff\x00\x30'
            m[0x3000:0x3000+len(clock)-6] = clock[6:]
        else:
            m[0x335f] = m[0x3312] = 0x60
        m[0xe456] = m[0xe459] = 0x60
        calls, lines, written = [], [], []
        for i in range(200000):
            if i%16 == 0:
                m[20] = (m[20]+1)&255
            if cpu.pc == 0xe456:
                start = m[0x344]+256*m[0x345]
                raw=bytes(m[start:m.index(155,start)])
                if raw and raw[0]&128:
                    self.assertTrue(all(v&128 for v in raw))
                lines.append(bytes(v&127 for v in raw).decode())
            if cpu.pc == 0xe459:
                self.assertEqual(m[0x30b], 88+len(calls)%2)
                calls.append(m[0x30a])
                self.assertEqual(m[0x304]+256*m[0x305],buf)
                self.assertEqual((m[0x302],m[0x308]),(113,48))
                m[0x303] = 138 if error or len(calls)==fail_at else 1
                line = 'SYDNEY  '+stamp if stamp and len(calls)>3 else 'TIME   AWAITING NTP'
                m[buf:buf+48] = b'WF1\1\0\10\0\0'+bytes(ord(c)-32 for c in line.ljust(40))
            if cpu.pc == 0x3312:
                written.append(m[t.DATE:t.DATE+6])
            if cpu.pc == 0x335f and driver is True:
                m[t.DATE:t.DATE+6] = written[-1]
            if cpu.pc == 0x2000:
                self.assertEqual(cpu.sp,255)
                if mode != 'command':
                    result = cpu.a if mode=='native' else m[212]+256*m[213]
                    return calls, (result,m[buf+6],m[buf:buf+6]), written
                return calls, lines[-1], written
            cpu.step()
        self.fail('No return to DOS')

    def test_sdk(self):
        for mode in ('native','basic'):
            calls,result,written = self.execute(mode=mode)
            self.assertEqual(calls,[6,3,0,0,2])
            self.assertEqual(result,(1,0,[17,12,26,15,4,59]))
            self.assertEqual(written,[result[2]])
            for args,status in [(dict(dos=False),1),(dict(driver=False),2),
                                (dict(fail_at=3),3),(dict(fail_at=5),3),
                                (dict(stamp=None),4),(dict(stamp='2026-02-29  00:00:00'),5)]:
                calls,result,written = self.execute(mode=mode,**args)
                self.assertEqual(result[:2],(0,status))
                if status != 2:
                    self.assertFalse(written)
                if status == 1:
                    self.assertFalse(calls)
                else:
                    self.assertEqual(calls[-1],2)
                if status == 4:
                    self.assertEqual(calls.count(0),180)

    def test_set(self):
        calls, msg, written = self.execute()
        self.assertEqual(calls,[6,3,0,0,2])
        self.assertEqual(written,[[17,12,26,15,4,59]])
        self.assertEqual(msg,'BW-DOS CLOCK SET  17.12.26  15:04:59')
        self.assertIn('29.02.28',self.execute('2028-02-29  00:00:00')[1])

    @unittest.skipUnless(os.getenv('BW_IMAGE'), 'Optional BW-DOS 1.5 image')
    def test_clock_sys(self):
        self.assertIn('CLOCK SET', self.execute(driver='real')[1])

    def test_failure(self):
        for stamp in ('2026-02-29  01:00:00','2026-04-31  00:00:00',
                      '2026-01-02  24:00:00','2026-12-01  00:0X:00'):
            calls, msg, written = self.execute(stamp)
            self.assertEqual(calls[-1],2)
            self.assertIn('INVALID', msg)
            self.assertFalse(written)
        self.assertIn('CLOCK.SYS', self.execute(driver=False)[1])
        self.assertIn('NO TIME', self.execute(None)[1])
        self.assertIn('NO PICO', self.execute(error=True)[1])
        self.assertFalse(self.execute(dos=False)[0])


if __name__ == '__main__':
    unittest.main()
