"""Run the generated 6502 command from a fresh load on each invocation."""
from pathlib import Path
import sys
import unittest

from py65.devices.mpu6502 import MPU

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import build_dark as d
from build_atari_suite import xex


class Dark(unittest.TestCase):
    def run_command(self, initial, expected):
        cpu = MPU()
        m = cpu.memory
        m[:] = list(range(256)) * 256
        m[709], m[710], m[712] = initial
        data = d.build()
        xex(data)
        m[d.BASE:d.BASE + len(data) - 12] = data[6:-6]
        cpu.pc = int.from_bytes(data[-2:], 'little')
        cpu.stPushWord(0x1fff)
        after = m.copy()
        after[709], after[710], after[712] = expected
        for _ in range(32):
            cpu.step()
            if cpu.pc == 0x2000:
                self.assertEqual(m, after)
                return m[709], m[710], m[712]
        self.fail('Failed to return to DOS')

    def test_toggle(self):
        blue = (202, 148, 0)
        dark = self.run_command(blue, (12, 0, 0))
        self.run_command(dark, blue)

    def test_other_palettes(self):
        for initial in [(0, 0, 0), (12, 148, 0), (12, 0, 42), (204, 192, 0)]:
            with self.subTest(initial=initial):
                self.run_command(initial, (12, 0, 0))


if __name__ == '__main__':
    unittest.main()
