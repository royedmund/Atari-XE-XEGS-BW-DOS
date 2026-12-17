"""ANTIC F text renderer. One 4x8 cell per nibble, two glyphs per byte."""
from asm6502 import seg

FONT, LIST = 0x5000, 0x8500
# Keep every 320-byte strip inside a single ANTIC 4K DMA bank.
STRIPS = [0x6100+i*320 for i in range(12)] + [0x7000+i*320 for i in range(12)] + [0x8600]
# Original 3x7 strokes, with a fourth pixel for wide letters and joins.
# Each hex digit is a scanline, most significant pixel on the left.
STROKES = [
    # space through /
    '0000000','4444040','aa00000','0afaFA0','46c6c40','a248a00','4a4ac60','4400000',
    '2444442','8444448','0a4e4a0','004e400','0000048','000e000','0000040','0224880',
    # digits and punctuation
    '6aaaaC0','4c444e0','c2248e0','c2422c0','aaae220','e8c22c0','68caa40','e224440',
    '4a4aa40','4aa62c0','0040040','0040048','0248420','00e0e00','0842480','c224040',
    # @ A-Z
    '4aeee86','4aaEaa0','cacaaC0','6888860','caaaac0','e8c88e0','e8c8880','688aa60',
    'aaEaaa0','e4444e0','6222a40','aacaaA0','88888e0','9ff9990','9ddbb90','4aaaa40',
    'caC8880','4aaaa42','caaCaa0','68c22c0','e444440','aaaaa60','aaaa440','999ff90',
    'aa44aa0','aa44440','e2248e0','6444446','0884220','c44444c','4a00000','000000f',
    # grave, lowercase, braces
    '8400000','00c6a60','88caaC0','0068860','226aa60','004ae60','248e880','006a62c',
    '88caaa0','40444e0','202222c','88acaA0','c4444e0','009ff90','00caaa0','004aa40',
    '00caC88','006a622','00ca880','006c2c0','44e4420','00aaa60','00aaa40','0099f60',
    '00a4aA0','00aa62c','00e48e0','2448442','4444444','8442448','05a0000'
]

def font():
    assert len(STROKES)==95 and all(len(s)==7 for s in STROKES)
    pages=bytearray()
    for line in range(8):
        for shift in (4,0):
            for code in range(256):
                glyph=code & 127
                bits=int(STROKES[glyph][line],16) if glyph<95 and line<7 else 0
                pages.append((bits ^ (15 if code&128 else 0)) << shift)
    return bytes(pages)

def segments():
    dl=bytearray([0x70,0x70,0x30])
    for addr in STRIPS:
        assert (addr&4095)+320<=4096
        dl.extend([0x4f,addr&255,addr>>8]+[15]*7)
    dl.extend([0x41,LIST&255,LIST>>8])
    assert len(dl)==256
    return seg(LIST,dl)+seg(FONT,font())

def emit(a,buf):
    E,L,I,R,A=a.e,a.label,a.i,a.r,a.a
    # Clear through the current LMS pointers, including after a reconnect.
    first=LIST+4
    L('bitmap')
    I(0xa2,0);L('erase')
    A(0x20,'wipe');E(0x8a,0x18);I(0x69,10);E(0xaa);I(0xe0,250);R(0xd0,'erase')
    E(0x60)
    L('wipe')
    for k in range(2):
        A(0xbd,first+k);A(0x8d,'page',1+k);A(0x8d,'tail',1+k)
    A(0xee,'tail',2)
    I(0xa0,0);I(0xa9,0)
    L('page');A(0x99,0);E(0xc8);R(0xd0,'page')
    I(0xa0,63);L('tail');A(0x99,0);E(0x88);R(0x10,'tail');E(0x60)

    L('update80')
    A(0xad,buf+6);R(0xf0,'block');I(0xc9,25);R(0x90,'rotate')
    A(0x20,'bitmap');A(0x4c,'block')
    # Recycle only the retired strip. Shift address pairs, never pixel data.
    L('rotate')
    I(0xa2,0)
    A(0xad,first);E(0x48);A(0xad,first+1);E(0x48)
    L('move')
    for k in range(2):
        A(0xbd,first+10+k);A(0x9d,first+k)
    E(0x8a,0x18);I(0x69,10);E(0xaa);I(0xe0,240);R(0xd0,'move')
    E(0x68);A(0x8d,first+241);E(0x68);A(0x8d,first+240)
    A(0x20,'wipe');A(0xce,buf+6);R(0xd0,'rotate')
    L('block')
    A(0xae,buf+5);I(0xe0,50);R(0x90,'paint');E(0x60)
    L('paint')
    # Split alternate bytes so a single Y index selects a pair.
    for i in range(40):
        A(0xad,buf+8+i);A(0x8d,'odd' if i%2 else 'even',i//2)
    A(0xbd,'offset');A(0xbc,'strip');E(0x18);A(0x79,first)
    for i in range(8):
        if i:
            E(0x18);A(0xad,'dst'+str(i-1),1);I(0x69,40)
        A(0x8d,'dst'+str(i),1)
        if i:A(0xad,'dst'+str(i-1),2)
        else:A(0xb9,first+1)
        I(0x69,0);A(0x8d,'dst'+str(i),2)
    I(0xa0,19);L('pair')
    for i in range(8):
        A(0xbe,'even');A(0xbd,FONT+512*i)
        A(0xbe,'odd');A(0x1d,FONT+512*i+256)
        L('dst'+str(i));A(0x99,0)
    E(0x88);R(0x10,'pair');E(0x60)
    L('strip');E(*[10*(i//2) for i in range(50)])
    L('offset');E(*([0,20]*25))
    L('even');E(*bytes(20));L('odd');E(*bytes(20))
