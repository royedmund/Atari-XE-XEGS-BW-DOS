"""DARK.COM: reversible 40x24 ANTIC 4 console for BW-DOS."""
from pathlib import Path
import sys
from asm6502 import ASM, seg

BASE = 0x4000
DL, FONT = 0xcb, 0xcd
MEMTOP, CHBAS, SDLSTL = 0x2e5, 0x2f4, 0x230
# PF0 = lettering, PF1 = detail, PF2 = paper, PF3 = inverse paper, BK = border.
REGS = (MEMTOP,MEMTOP+1,CHBAS,0x2c4,0x2c5,0x2c6,0x2c7,0x2c8)
PALETTE = (0xbc,0xb8,0,0xb4,0)
MAGIC = b'DRK4'

# Each octal digit represents a three-pixel scanline. The fourth column
# separates adjacent characters. Lowercase descenders use the last row.
ROWS = {
    ' ': '0', '!':'222202', '"':'550', '#':'575755', '$':'276327',
    '%':'510245', '&':'252656', "'":'220', '(':'122221', ')':'422224',
    '*':'052750', '+':'002720', ',':'0000024', '-':'000700', '.':'000002',
    '/':'011244', ':':'002002', ';':'0020024', '<':'012421', '=':'007070',
    '>':'042124', '?':'251202', '@':'255746', '[':'322223', ']':'622226',
    '^':'250', '_':'0000007', '\\':'044211', '|':'2222222', '~':'035600',
    '`':'420', '{':'124221', '}':'421224',
}
for start, shapes in [
    ('0','257552 262227 611247 611216 557111 746116 346552 711222 252552 255316'),
    ('A','255755 656556 344443 655556 746447 746444 344553 557555 722227 111152 556655 444447 575555 557755 255552 655644 255571 655655 342116 722222 555552 555522 555575 552255 552222 712447'),
    ('a','0061353 4465556 0034443 1135553 0025743 1246444 00355316 4465555 0202222 01011152 4456655 6222223 0057755 0065555 0025552 00655644 00355311 0056444 0034216 2272221 0055553 0055522 0055775 0055255 00555316 0071247')
]:
    for i, shape in enumerate(shapes.split()):
        ROWS[chr(ord(start)+i)] = shape


def font():
    data = bytearray()
    for code in range(128):
        asc = code+32 if code < 64 else code-64 if code < 96 else code
        shape = ROWS.get(chr(asc))
        if shape:
            # The high screen-code bit switches 11 from black to PF3,
            # keeping the editor's inverse-space cursor visible.
            if len(shape)==6:
                shape='0'+shape
            for row in shape.ljust(8,'0'):
                bits = sum(2 << (2*i+2) for i in range(3) if int(row)&(1<<i))
                data.append(255 ^ bits)
        else:
            data.extend(bytes(8))  # filled from the XL/XE ROM at runtime
    return data


def build():
    a=ASM(BASE)
    A,I,E,L,R=a.a,a.i,a.e,a.label,a.r
    def put(addr,v):
        I(0xa9,v);A(0x8d,addr)
    def check(value):
        I(0xc9,value);E(0xf0,3);A(0x4c,'done')
    def equal(addr):
        A(0xcd,addr);E(0xf0,3);A(0x4c,'done')
    def load(ptr,y):
        I(0xa0,y);I(0xb1,ptr)
    def set_lines(mode):
        I(0xa9,mode|0x40);I(0xa0,3);I(0x91,DL)
        I(0xa9,mode);I(0xa0,28);L('lines'+str(mode))
        I(0x91,DL);E(0x88);I(0xc0,5);R(0xd0,'lines'+str(mode))
    E(0x08,0xd8) # PHP, CLD
    for p in range(DL,FONT+2):I(0xa5,p);E(0x48)
    for i in range(2):A(0xad,SDLSTL+i);I(0x85,DL+i)
    # Only touch a normal 40x24 OS list with a single LMS and JVB.
    I(0xa5,DL+1);I(0xc9,0x50);E(0xb0,3);A(0x4c,'done')
    I(0xc9,0xc0);E(0x90,3);A(0x4c,'done')
    for y in range(3):load(DL,y);check(0x70)
    for y,addr in [(4,0x58),(5,0x59),(30,SDLSTL),(31,SDLSTL+1)]:
        load(DL,y);equal(addr)
    load(DL,29);check(0x41)
    load(DL,3);I(0x29,0x40);check(0x40)
    load(DL,3);I(0x29,0xbf);A(0x8d,'mode')
    I(0xa0,28);L('validate')
    I(0xb1,DL);equal('mode');E(0x88);I(0xc0,5);R(0xd0,'validate')
    # Place the font at the highest 1 KiB boundary with room above it
    # for the saved registers. Require normal MEMTOP before reserving RAM.
    I(0xa9,0);I(0x85,FONT)
    I(0xa5,DL);E(0x38);I(0xe9,len(MAGIC)+len(REGS))
    I(0xa5,DL+1);I(0xe9,4);I(0x29,0xfc);I(0x85,FONT+1)
    # Require a whole free page above MEMLO before allocating the font.
    A(0xcd,0x2e8);E(0x90,2,0xd0,3);A(0x4c,'done')
    E(0x18);I(0x69,4);I(0x85,FONT+1)
    A(0xad,'mode');I(0xc9,4);E(0xf0,3);A(0x4c,'install')
    # Restore only if this exact installation is still active.
    I(0xa5,FONT+1);E(0x38);I(0xe9,4);equal(CHBAS)
    E(0x38);I(0xe9,1);equal(MEMTOP+1)
    A(0xad,MEMTOP);check(255)
    for i,c in enumerate(MAGIC):load(FONT,i);check(c)
    set_lines(2)
    for i,p in enumerate(REGS):load(FONT,len(MAGIC)+i);A(0x8d,p)
    A(0x4c,'done')
    L('install')
    A(0xad,'mode');check(2)
    A(0xad,MEMTOP);E(0x18);I(0x69,1);equal(SDLSTL)
    # CMP above changes carry. Derive the page carry from the DL low byte.
    I(0xa5,DL);I(0xc9,1);A(0xad,SDLSTL+1);I(0xe9,0);equal(MEMTOP+1)
    for i,c in enumerate(MAGIC):I(0xa0,i);I(0xa9,c);I(0x91,FONT)
    for i,p in enumerate(REGS):I(0xa0,len(MAGIC)+i);A(0xad,p);I(0x91,FONT)
    I(0xa5,FONT+1);E(0x38);I(0xe9,4);I(0x85,FONT+1)
    E(0x38);I(0xe9,1);A(0x8d,MEMTOP+1);put(MEMTOP,255)
    # Preserve graphic characters by reducing each 2-dot ROM pair to one pixel.
    I(0xa2,0);L('graphics');A(0xbd,0xe200);E(0xa8);A(0xb9,'pairs')
    A(0x9d,'charset',512);E(0xe8);R(0xd0,'graphics')
    for i in range(4):
        I(0xa0,0);L('page'+str(i));A(0xb9,'charset',i*256);I(0x91,FONT)
        E(0xc8);R(0xd0,'page'+str(i))
        if i<3:I(0xe6,FONT+1)
    I(0xa5,FONT+1);E(0x38);I(0xe9,3);A(0x8d,CHBAS)
    for i,c in enumerate(PALETTE):put(0x2c4+i,c)
    set_lines(4)
    L('done')
    for p in reversed(range(DL,FONT+2)):E(0x68);I(0x85,p)
    E(0x28,0x60)
    L('mode');E(0)
    L('pairs')
    for byte in range(256):
        E(sum((1 if byte & (3<<i) else 3)<<i for i in range(0,8,2)))
    L('charset');E(*font())
    return b'\xff\xff'+seg(BASE,a.finish())+seg(0x2e0,BASE.to_bytes(2,'little'))


if __name__=='__main__':
    path=Path(sys.argv[1]) if len(sys.argv)>1 else Path('DARK.COM')
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(build())
