"""Native BW-DOS clients for the Pico video console."""
from pathlib import Path
import sys
import pico_bus as bus
import pico_protocol as api
import pico_ui as ui
from asm6502 import ASM,seg
BASE,BUF,SCREEN,DL,CH,SHFLOK=0x4000,0x6000,0x8000,0x8400,0x2fc,0x2be
CLIENTS={'TERM80':71,'TERM30':73,'VGATEST':75,'VGAALT':76,'ANSI80':86,'VGA8':88,'NETTERM':130}
def build(name):
    ansi=name.startswith('ANSI') or name=='NETTERM'
    shell=name=='NETTERM'
    diag=name.startswith('VGA')
    cmd=api.OPS[CLIENTS[name]][2]
    a=ASM(BASE)
    E,L,I,R,A=a.e,a.label,a.i,a.r,a.a
    panel=ui.UI(a,SCREEN)
    def put(p,v):I(0xa9,v);A(0x8d,p)
    def js(s):A(0x20,s)
    def j(s):A(0x4c,s)
    def far(branch,s):E(branch^0x20,3);j(s)
    def cio(command):put(0x352,command);I(0xa2,16);js(0xe456)
    regs=(0x22f,0x230,0x231,0x2f3,0x2f4,0x2c5,0x2c6,0x2c8,0x26f,SHFLOK)
    E(0xd8)
    A(0xad,0x350);I(0xc9,255);R(0xf0,'open');E(0x60)
    L('open')
    for i in range(2):
        a.lo(0xa9,'keyboard',bool(i));A(0x8d,0x354+i)
    put(0x35a,4);put(0x35b,0);cio(3)
    A(0xad,0x353);I(0xc9,1);R(0xf0,'start');E(0x60)
    L('start')
    for i,p in enumerate(regs):A(0xad,p);A(0x8d,'saved',i)
    put(SHFLOK,0);put('live',0);put(0x22f,0);js('frame');js('menu')
    for p,v in [(0x230,DL&255),(0x231,DL>>8),(0x2f3,2),(0x2f4,0xe0),*ui.PALETTE,(0x26f,0),(0x22f,0x22)]:put(p,v)
    put(CH,255);put('tag',0x58);I(0xa9,cmd);j('send')
    # The Pico renders independently. Reserve SIO for keys and lease refresh.
    L('loop')
    if diag:js('frame')
    A(0xad,0xd01f);I(0x29,2);far(0xf0,'exit')
    A(0xad,CH);I(0xc9,255);R(0xd0,'key')
    if not diag:
        # RTCLOK low byte, modulo 256. Read CH and SELECT on every pass.
        A(0xad,0x14);E(0x38);A(0xed,'tick')
        A(0xae,'live');R(0xf0,'host_wait')
        I(0xc9,16);R(0x90,'loop');j('status')
        L('host_wait');I(0xc9,2);R(0x90,'loop')
        L('status')
    I(0xa9,0);j('send')
    L('key');put(0x358,0);put(0x359,0);cio(7)
    A(0x8d,'char');A(0xad,0x353);I(0xc9,1);far(0xd0,'exit')
    A(0xad,'tag');I(9,2);A(0x8d,'tag');A(0xad,'char')
    L('send');js('transfer');far(0xf0,'error')
    if not diag:A(0xad,0x14);A(0x8d,'tick')
    A(0xad,BUF+7);I(0xc9,86);far(0xd0,'error')
    A(0xad,'tag');I(0x29,0xfd);I(0x49,1);A(0x8d,'tag')
    A(0xad,BUF+4);A(0xcd,'live');R(0xf0,'row')
    A(0x8d,'live');I(0xc9,0);R(0xf0,'offline')
    put(SHFLOK,0);js('dashboard');j('row')
    L('offline');js('menu')
    L('row');A(0xae,BUF+5);I(0xe0,24);far(0xb0,'loop')
    for i,label in enumerate(('low','high')):
        A(0xbd,label);A(0x8d,'store',1+i)
    I(0xa2,39);L('copy');A(0xbd,BUF+8)
    L('store');A(0x9d,SCREEN);E(0xca);R(0x10,'copy');j('loop')
    # Save the failed transfer status before the close command replaces DSTATS.
    L('error');A(0xad,0x303);E(0x48);js('close');js('clear')
    panel.text(6,2,'VGA SESSION FAILED / SIO HEX')
    E(0x68);js('hexbyte');A(0x8e,SCREEN+6*40+31);A(0x8d,SCREEN+6*40+32)
    panel.text(8,2,'EXIT WIFISYNC AND STOP PLAYBACK')
    panel.text(10,2,'RUN VGA8DIAG / PICO FW 0.7.41')
    panel.text(15,2,'PRESS ANY KEY TO EXIT')
    put(CH,255);L('wait');A(0xad,CH);I(0xc9,255);R(0xf0,'wait');j('restore')
    L('close');put('tag',0x58);I(0xa9,2);js('transfer');E(0x60)
    L('exit');js('close')
    L('restore');cio(12);put(0x22f,0);js('frame')
    for i,p in enumerate(regs[1:],1):A(0xad,'saved',i);A(0x8d,p)
    A(0xad,'saved');A(0x8d,0x22f);put(CH,255);js('frame');E(0x60)
    L('clear');I(0xa2,0);I(0xa9,0);L('blank')
    for i in range(4):A(0x9d,SCREEN+256*i)
    E(0xe8);R(0xd0,'blank')
    panel.text(0,0,ui.title(name+'  /  VGA','0.7.41'))
    for row in (2,18):panel.text(row,0,bytes([128]*40))
    E(0x60)
    L('menu');js('clear')
    if diag:panel.text(5,2,"STARTING DISPLAY TEST")
    elif shell:
        panel.text(11,0,'VGA PROMPT: HELP / INFO / JOIN')
        panel.text(20,0,ui.options('TYPE TELNET HOST OR PING HOST'))
        panel.text(22,0,ui.options('SELECT EXIT / WIFI.CFG REQUIRED'))
    else:
        panel.text(11,0,'HOST:PORT   /   RETURN FOR DEFAULT')
        panel.text(20,0,ui.options('ESC CLEAR    RETURN CONNECT'))
        panel.text(22,0,ui.options('SELECT EXIT    TELNET IS PLAIN TEXT'))
    E(0x60)
    L('dashboard');js('clear')
    panel.text(4,2,'SESSION     ONLINE')
    panel.text(6,2,'DISPLAY     VGA PANEL   80 X '+('30' if cmd==23 else '25'))
    if ansi:
        panel.text(10,2,'TERMINAL    ANSI 8 COLOURS / PC BOXES')
        panel.text(16,2,'FONT        TERM80  8 X 16')
    panel.text(12,2,'CHECK 8 COLOURS / GP10 GP11 GP12' if cmd==30 else 'CHECK SYNC AND COLOUR BARS' if diag else 'KEYBOARD    ATARI XEGS')
    panel.text(14,2,'VSYNC       GP14' if diag else 'RETURN      CR + LF')
    panel.text(20,2,ui.options('SELECT DISCONNECT AND EXIT'))
    panel.text(22,2,'ATARI  /  VGA8 SESSION CONTROL')
    E(0x60);panel.frame(0x14);panel.hexbyte()
    bus.emit(a,'transfer','wifi',BUF,high='tag')
    for shift,label in ((0,'low'),(8,'high')):
        L(label);E(*[((SCREEN+40*i)>>shift)&255 for i in range(24)])
    L('keyboard');E(75,58,155)
    L('saved');E(*bytes(len(regs)))
    for label in ('tag','live','char','tick'):L(label);E(0)
    code=panel.finish()
    assert BASE+len(code)<BUF
    return b'\xff\xff'+seg(BASE,code)+seg(DL,ui.display(SCREEN,DL))+seg(0x2e0,bytes([0,BASE>>8]))
if __name__=='__main__':
    for name in CLIENTS:
        (Path(sys.argv[1])/(name+'.COM')).write_bytes(build(name))
