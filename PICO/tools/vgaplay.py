"""Optional JUKEBOX backend. The Atari owns the ANTIC 4 analyser."""
from asm6502 import seg
import pico_bus as bus
import pico_ui as ui

DL=0x7300
BARS=0x7400
FONT=0x8800
STATES=('READY','CHOOSE FOLDER','NO MIDI FILES','NO FOLDERS','LOADING',
        'WAITING FOR USB','PLAYING','FINISHED','MIDI FORMAT ERR','FILE ERROR',
        'SIZE ERROR','USB ERROR','STOPPED','SIO / SD ERROR')

def display(screen):
    # Four text lines and twenty ANTIC 4 rows. Two character cells per voice.
    code=bytearray([0x70]*3)
    def line(mode,address):
        code.extend((0x40|mode,address&255,address>>8))
    line(2,screen)
    line(2,screen+440)
    for row in range(20):line(4,BARS+row*40)
    line(2,0x72c0)
    line(2,screen+480)
    code.extend([0x41,DL&255,DL>>8])
    labels=ui.codes('    '+' '.join('1234567890ABCDEF')+'     ')
    return seg(DL,code)+seg(BARS,bytes(800))+seg(0x72c0,labels)

def emit(a):
    L,E,A,I=a.label,a.e,a.a,a.i
    def put(addr,n):I(0xa9,n);A(0x8d,addr)
    def call(label):A(0x20,label)
    def show(addr):put(0x230,addr&255);put(0x231,addr>>8)
    L('visual')
    for addr,n in [(0x2c4,0x98),(0x2c5,0xce),(0x2c6,0x02),(0x2c7,0x3a),(0x2c8,0)]:
        put(addr,n)
    # Text uses PF1 against PF2. Row colours range from blue to green to orange.
    show(DL);E(0x60)
    L('analyse')
    I(0xa2,15);L('voice')
    A(0xbc,'offset');A(0xb9,0x7009);E(0xa8);A(0xb9,'energy')
    A(0xdd,'level');a.r(0xb0,'attack')
    A(0xbd,'level');E(0x38);I(0xe9,1)
    L('attack');A(0x9d,'level');E(0xa8)
    E(0x8a,0x0a,0xaa)
    for row in range(20):
        I(0xa9,0);I(0xc0,20-row);E(0x90,2)
        I(0xa9,100+(130 if row<4 else 1 if row<12 else 0))
        A(0x9d,BARS+row*40+4)
        E(0x90,3,0x18);I(0x69,3);A(0x9d,BARS+row*40+5)
    E(0x8a,0x4a,0xaa,0xca);E(0x30,3);A(0x4c,'voice');E(0x60)
    L('offset');E(*(3*i for i in range(16)))
    L('energy');E(*(min(20,(v*20+126)//127) for v in range(256)))
    L('options')
    A(0xad,'mute')
    for name in ('skip','loop','random'):E(0x0a);A(0x0d,name)
    A(0xcd,'old_flags');a.r(0xf0,'same_flags')
    A(0x8d,'old_flags');I(0xa2,253);call('vga')
    L('same_flags');E(0x60)
    L('old_flags');E(255)
    L('vga_open');E(0)
    bus.emit(a,'vga','metadata',0x7100,high=None)

def glyphs():
    # 00 is background. 01/10/11 select PF0/PF1/PF2 (PF3 for inverse characters).
    return seg(FONT+800,b''.join(bytes([0]+[bits]*6+[0])
        for bits in (0x55,0xaa,0xff,0x54,0xa8,0xfc)))
