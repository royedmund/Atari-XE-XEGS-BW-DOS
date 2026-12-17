"""DARK.COM sets the BW-DOS text palette and returns without clearing the screen."""
from pathlib import Path
import sys
from asm6502 import ASM, seg

BASE = 0x4000
# ANTIC 2 shares the background hue with the letters. Use the lowest
# background luminance, bright green letters and a separate black border.
PALETTE = ((0x02C5, 0xCC), (0x02C6, 0xC0), (0x02C8, 0x00))


def build():
    a = ASM(BASE)
    for shadow, colour in PALETTE:
        a.i(0xA9, colour)  # LDA #colour
        a.a(0x8D, shadow)  # STA OS colour shadow, copied to GTIA each VBL
    a.e(0x60)              # RTS to BW-DOS
    return b'\xff\xff' + seg(BASE, a.finish()) + seg(0x02E0, BASE.to_bytes(2, 'little'))


if __name__ == '__main__':
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path('DARK.COM')
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(build())
