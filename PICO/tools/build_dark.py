"""DARK.COM toggles the standard BW-DOS 40-column console palette."""
from pathlib import Path
import sys

from asm6502 import ASM, seg

BASE = 0x4000
# ANTIC 2 uses COLOR1 for text luminance, COLOR2 for the shared hue
# and paper luminance, and COLOR4 for the border. Keep the ROM glyphs.
COLOURS = (0x02C5, 0x02C6, 0x02C8)
DARK = (0x0C, 0x00, 0x00)
BLUE = (0xCA, 0x94, 0x00)


def build():
    a = ASM(BASE)

    def palette(values):
        for address, value in zip(COLOURS, values):
            a.i(0xA9, value)    # LDA immediate
            a.a(0x8D, address)  # STA shadow
        a.e(0x60)               # RTS to DOS

    # A second run selects standard blue without reserving resident RAM.
    for address, value in zip(COLOURS, DARK):
        a.a(0xAD, address)
        a.i(0xC9, value)
        a.r(0xD0, 'dark')
    palette(BLUE)
    a.label('dark')
    palette(DARK)
    return b'\xff\xff' + seg(BASE, a.finish()) + seg(0x02E0, BASE.to_bytes(2, 'little'))


if __name__ == '__main__':
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path('DARK.COM')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(build())
