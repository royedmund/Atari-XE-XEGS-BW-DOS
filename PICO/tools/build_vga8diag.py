"""Standalone RGB111 test for the 0.7.42 trial. Run from PICO/tools."""
from asm6502 import ASM,seg
import pico_ui as ui, pico_bus as bus
from pathlib import Path
BASE,BUF,SCREEN,DL,CH=0x4000,0x6000,0x8000,0x8400,0x2fc

def build():
    a=ASM(BASE)
    E,L,I,R,A=a.e,a.label,a.i,a.r,a.a
    panel=ui.UI(a,SCREEN)
    def put(p,v):I(0xa9,v);A(0x8d,p)
    def js(s):A(0x20,s)
    def jump(s):A(0x4c,s)
    def fail(s):E(0xd0,3);jump(s)
    def check(p,v,s):
        A(0xad,p);I(0xc9,v);E(0xf0,3);jump(s)
    def number(p,r,c):
        d=SCREEN+40*r+c
        A(0xad,p);js('hexbyte');A(0x8e,d);A(0x8d,d+1)
    def call(s,op,row,err):
        I(0xa9,op);js(s);E(0x48);number(0x303,row,17);E(0x68);fail(err)
        panel.text(row,21,'OK')
    regs=(0x22f,0x230,0x231,0x2f3,0x2f4,0x2c5,0x2c6,0x2c8,0x26f)
    E(0xd8)
    for i,p in enumerate(regs):A(0xad,p);A(0x8d,'saved',i)
    put(CH,255);put(0x22f,0);js('frame')
    I(0xa2,0);I(0xa9,0);L('blank')
    for i in range(4):A(0x9d,SCREEN+256*i)
    E(0xe8);R(0xd0,'blank')
    panel.text(0,0,ui.title('VGA8 DIAGNOSTIC','1.2'))
    panel.text(2,2,'TEST           SIO REPLY  / HEX')
    for i,k in enumerate(('PICO ID','RT1 FLAGS','VGA8 START','VGA8 POLL','GFX PROBE','GFX OPEN','TOP BARS','BOTTOM BARS')):
        panel.text(4+i,2,k)
    panel.text(22,1,ui.options('SELECT OR ANY KEY TO EXIT'))
    for p,v in [(0x230,DL&255),(0x231,DL>>8),(0x2f3,2),(0x2f4,0xe0),*ui.PALETTE,(0x26f,0),(0x22f,0x22)]:put(p,v)
    call('id',0,4,'bad')
    for i,k in enumerate((4,5,7)):number(BUF+k,4,25+i*3)
    for k,v in ((4,0),(5,7),(7,42)):check(BUF+k,v,'version')
    panel.text(14,2,'PICO FW 0.7.42 CONFIRMED')
    call('rt',0,5,'bad');number(BUF+37,5,25)
    A(0xad,BUF+37);I(0x29,7);E(0xf0,3);jump('busy')
    put('tag',88);call('wf',30,6,'fallback')
    number(BUF+7,6,25);check(BUF+7,86,'fallback')
    panel.text(17,2,'VGA8 ACCEPTED')
    L('poll');js('delay');fail('stopwf')
    A(0xad,'tag');I(0x49,1);A(0x8d,'tag')
    panel.text(7,21,'  ');call('wf',0,7,'fallback')
    number(BUF+7,7,25);check(BUF+7,86,'fallback');jump('poll')
    L('stopwf');I(0xa9,2);js('wf');jump('exit')
    L('fallback')
    panel.text(17,2,'VGA8 FAILED / TRYING GFX1')
    for op,row in ((2,12),(14,13)):
        I(0xa9,op);js('wf');R(0xf0,'skip'+str(op))
        I(0xa2,39);L('copy'+str(op));A(0xbd,BUF+8);A(0x9d,SCREEN+40*row);E(0xca);R(0x10,'copy'+str(op))
        L('skip'+str(op))
    call('gfx',0,8,'bad');check(BUF+5,0,'busy')
    call('gfx',1,9,'gfxerr');check(BUF+5,1,'gfxerr')
    for i,y in enumerate((0,240)):
        I(0xa2,83);L('fill'+str(i));A(0xbd,'bars');A(0x9d,BUF);E(0xca);R(0x10,'fill'+str(i))
        put(BUF,y);call('draw',7,10+i,'gfxerr')
    panel.text(18,2,'GFX1 ACCEPTED / CHECK COLOUR BARS')
    L('hold');js('delay');fail('close')
    I(0xa9,0);js('gfx');fail('gfxerr');check(BUF+5,1,'gfxerr');jump('hold')
    L('close');I(0xa9,2);js('gfx');jump('exit')
    L('gfxerr');I(0xa9,2);js('gfx')
    L('bad');panel.text(19,2,'TEST FAILED / NOTE SIO CODES');jump('wait')
    L('version');panel.text(17,2,'EXPECTED 00 07 29 / TEST SKIPPED');jump('wait')
    L('busy');panel.text(17,2,'PICO BUSY / CLOSE OTHER SESSIONS')
    L('wait');js('delay');R(0xd0,'wait')
    L('exit');put(0x22f,0);js('frame')
    for i,p in enumerate(regs[1:],1):A(0xad,'saved',i);A(0x8d,p)
    A(0xad,'saved');A(0x8d,0x22f);put(CH,255);js('frame');E(0x60)
    L('delay');I(0xa2,30);L('tick');js('frame')
    A(0xad,CH);I(0xc9,255);R(0xd0,'done')
    A(0xad,0xd01f);I(0x29,2);R(0xf0,'done');E(0xca);R(0xd0,'tick')
    I(0xa9,1);E(0x60);L('done');I(0xa9,0);E(0x60)
    panel.frame(20);panel.hexbyte()
    for label,service in [('id','id'),('rt','realtime'),('wf','wifi'),('gfx','gfx_control'),('draw','gfx_draw')]:
        bus.emit(a,label,service,BUF,high='tag' if label=='wf' else 0)
    L('bars');E(0,0,240,0,*[c for c in (255,63,248,56,199,7,192,0) for _ in range(10)])
    L('tag');E(0);L('saved');E(*bytes(len(regs)))
    code=panel.finish()
    assert BASE+len(code)<BUF
    return b'\xff\xff'+seg(BASE,code)+seg(DL,ui.display(SCREEN,DL))+seg(0x2e0,bytes([0,BASE>>8]))
if __name__=='__main__':Path('VGA8DIAG.COM').write_bytes(build())
