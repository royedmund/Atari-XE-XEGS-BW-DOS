"""Generate both GFX1 Mandelbrot clients; Atari computes, Pico draws rows."""
from pathlib import Path
from asm6502 import ASM, seg
import pico_protocol as api
import argparse
ROOT=Path(__file__).resolve().parents[1]
DEMO=ROOT/'atari/demos/mandelbrot'
BASE,BUF=0x4000,0x6000
# Escape count 1..24; 0 is the interior. Hardware RGB332, not xterm indices.
PALETTE=[0]+[api.rgb332(*rgb) for rgb in [
    (0,0,85),(0,36,170),(0,73,255),(0,109,255),(0,146,255),
    (0,182,255),(0,219,255),(0,255,255),(36,255,170),(73,255,85),
    (109,255,0),(146,255,0),(182,255,0),(219,255,0),(255,255,0),
    (255,219,0),(255,182,0),(255,146,0),(255,109,0),(255,73,0),
    (255,36,0),(255,0,85),(255,73,170),(255,255,255)]]

def fractal(cx,cy):
    """Q6 reference, including the signed-byte escape and rounded-square cross term."""
    x=y=i=0
    while True:
        xx=x*x//64;yy=y*y//64
        if xx+yy>=256:return PALETTE[i]
        if i==24:return 0
        i+=1
        x,y=cx+xx-yy,cy+(x+y)**2//64-xx-yy
        if not(-128<=x<=127 and -128<=y<=127):return PALETTE[i]

def basic():
    # Enter this complete ATASCII listing; do not ENTER PICOBUS separately.
    body='''10 REM PICO GFX1 MANDELBROT / ATARI BASIC
20 GOSUB 8000
30 DIM PA(24):RESTORE 7900
40 FOR K=0 TO 24:READ PA(K):NEXT K
50 DX=2:REM SET DX=1 FOR 80X60 FULL DETAIL
60 PRINT "PICO / VGA MANDELBROT"
70 PRINT "SELECT TO EXIT":OP=100:GOSUB 8500
80 IF ST<>1 THEN PRINT "GFX1 FW REQUIRED":END
90 IF PEEK(B+5)<>0 THEN PRINT "VGA GFX BUSY":END
100 OP=101:TRAP 700:GOSUB 8500
110 IF ST<>1 OR PEEK(B+5)<>1 THEN GOTO 700
120 FOR MY=0 TO 59 STEP DX
130 CY=-90+3*MY
140 FOR MX=0 TO 79 STEP DX
150 CX=-160+3*MX:ZX=0:ZY=0:IT=0
160 XX=INT(ZX*ZX/64):YY=INT(ZY*ZY/64)
170 IF XX+YY>=256 THEN GOTO 240
180 IF IT=24 THEN CC=0:GOTO 250
190 IT=IT+1:ZZ=CX+XX-YY
200 ZY=CY+INT((ZX+ZY)*(ZX+ZY)/64)-XX-YY:ZX=ZZ
210 IF ZX<-128 OR ZX>127 OR ZY<-128 OR ZY>127 THEN GOTO 240
220 GOTO 160
240 CC=PA(IT)
250 FOR K=0 TO DX-1:POKE B+4+MX+K,CC:NEXT K
260 IF INT(PEEK(53279)/2)-2*INT(PEEK(53279)/4)=0 THEN GOTO 600
270 NEXT MX
280 NN=8*MY:POKE B,NN-256*INT(NN/256):POKE B+1,INT(NN/256)
290 POKE B+2,8*DX:POKE B+3,0
300 OP=110:GOSUB 8500:IF ST<>1 THEN GOTO 700
310 NEXT MY
320 PRINT "DONE - SELECT TO EXIT"
330 TK=PEEK(20)
340 IF INT(PEEK(53279)/2)-2*INT(PEEK(53279)/4)=0 THEN GOTO 600
350 TT=PEEK(20)-TK:IF TT<0 THEN TT=TT+256
360 IF TT<50 THEN GOTO 340
370 OP=100:GOSUB 8500:IF ST<>1 OR PEEK(B+5)<>1 THEN GOTO 700
380 GOTO 330
600 TRAP 40000:OP=102:GOSUB 8500:END
700 TRAP 40000:PRINT "VGA GFX ERROR ";ST:OP=102:GOSUB 8500:END
'''
    data=''.join(f'{7900+i} DATA '+','.join(map(str,PALETTE[i:i+10]))+'\n' for i in range(0,len(PALETTE),10))
    return body+data+'\n'.join(api.basic().splitlines()[9:])+'\n'

def native(return_labels=False):
    a=ASM(BASE)
    E,L,I,A,R=a.e,a.label,a.i,a.a,a.r
    def put(p,v):I(0xa9,v);A(0x8d,p)
    def js(p):A(0x20,p)
    def j(p):A(0x4c,p)
    def far(op,p):E(op^0x20,3);j(p)
    def word(p,v):put(p,v&255);put(p+'hi',v>>8&255)
    def copyletter(p,q):A(0xad,p);A(0x8d,q)
    def msg(name):
        a.lo(0xa9,name);A(0x8d,0x344);a.lo(0xa9,name,True);A(0x8d,0x345)
        I(0xa9,len(messages[name]));A(0x8d,0x348);put(0x349,0)
        put(0x342,9);I(0xa2,0);js(0xe456)
    messages={'title':b'\x9bPICO / VGA MANDELBROT\x9b6502 Q6 - SELECT TO EXIT\x9b',
              'done':b'\x9bDONE - SELECT TO EXIT\x9b',
              'error':b'\x9bGFX1 UNAVAILABLE / SIO ERROR\x9b'}
    L('main');E(0xd8);msg('title')
    js('api_vga_gfx_probe');far(0xf0,'unavailable')
    A(0xad,BUF+5);far(0xd0,'unavailable')
    js('api_vga_gfx_open');far(0xf0,'failed')
    A(0xad,BUF+5);I(0xc9,1);far(0xd0,'failed')
    put('row',0);word('cy',-90)
    L('row_loop');put('col',0);word('cx',-160)
    L('col_loop');A(0xad,0xd01f);I(0x29,2);far(0xf0,'exit')
    js('escape');A(0xae,'col');A(0x9d,BUF+4)
    # CX is a signed 16-bit coordinate; add 3 each sample.
    E(0x18);A(0xad,'cx');I(0x69,3);A(0x8d,'cx')
    A(0xad,'cxhi');I(0x69,0);A(0x8d,'cxhi')
    A(0xee,'col');A(0xad,'col');I(0xc9,80);R(0xd0,'col_loop')
    # Packet [y little endian, height, reserved, 80 RGB332 colours].
    A(0xae,'row');A(0xbd,'rowlo');A(0x8d,BUF);A(0xbd,'rowhi');A(0x8d,BUF+1)
    put(BUF+2,8);put(BUF+3,0);js('api_vga_tile_row');far(0xf0,'failed')
    E(0x18);A(0xad,'cy');I(0x69,3);A(0x8d,'cy')
    A(0xad,'cyhi');I(0x69,0);A(0x8d,'cyhi')
    A(0xee,'row');A(0xad,'row');I(0xc9,60);far(0xd0,'row_loop')
    msg('done');L('watch');copyletter(0x14,'tick')
    L('wait');A(0xad,0xd01f);I(0x29,2);R(0xf0,'exit')
    A(0xad,0x14);E(0x38);A(0xed,'tick');I(0xc9,50);R(0x90,'wait')
    js('api_vga_gfx_probe');R(0xf0,'failed');A(0xad,BUF+5);I(0xc9,1);R(0xf0,'watch')
    L('failed');js('api_vga_gfx_close')
    L('unavailable');msg('error');E(0x60)
    L('exit');js('api_vga_gfx_close');E(0x60)

    # A pixel is signed Q6. Squared Q6 values are looked up rather
    # than multiplying. (x+y)^2-x^2-y^2 gives the cross term.
    L('escape');put('zx',0);put('zy',0);put('iter',0)
    L('iterate')
    for v,s in [('zx','xx'),('zy','yy')]:
        A(0xae,v);A(0xbd,'sqlo');A(0x8d,s);A(0xbd,'sqhi');A(0x8d,s+'hi')
    E(0x18);A(0xad,'xx');A(0x6d,'yy')
    A(0xad,'xxhi');A(0x6d,'yyhi');far(0xd0,'escaped')
    A(0xae,'iter');I(0xe0,24);R(0xd0,'step');I(0xa9,0);E(0x60)
    L('step');A(0xee,'iter')
    # new X = cx + xx - yy
    E(0x18);A(0xad,'cx');A(0x6d,'xx');A(0x8d,'nx')
    A(0xad,'cxhi');A(0x6d,'xxhi');A(0x8d,'nxhi')
    E(0x38);A(0xad,'nx');A(0xed,'yy');A(0x8d,'nx')
    A(0xad,'nxhi');A(0xed,'yyhi');A(0x8d,'nxhi')
    # sum index = (zx XOR 128)+(zy XOR 128) in [0,510].
    A(0xad,'zx');I(0x49,128);A(0x8d,'tmp')
    A(0xad,'zy');I(0x49,128);E(0x18);A(0x6d,'tmp');E(0xaa)
    R(0xb0,'upper_sum')
    A(0xbd,'sumlo');A(0x8d,'ny');A(0xbd,'sumhi');j('sum_hi')
    L('upper_sum');A(0xbd,'sumlo',256);A(0x8d,'ny');A(0xbd,'sumhi',256)
    L('sum_hi');A(0x8d,'nyhi')
    for v,op in [('cy',0x6d),('xx',0xed),('yy',0xed)]:
        E(0x18 if op==0x6d else 0x38)
        A(0xad,'ny');A(op,v);A(0x8d,'ny')
        A(0xad,'nyhi');A(op,v+'hi');A(0x8d,'nyhi')
    # A signed byte fits iff high equals sign extension of low.
    for v,d in [('nx','zx'),('ny','zy')]:
        A(0xad,v);R(0x30,v+'_negative')
        A(0xad,v+'hi');R(0xd0,'escaped');j(v+'_fits')
        L(v+'_negative');A(0xad,v+'hi');I(0xc9,255);R(0xd0,'escaped')
        L(v+'_fits');copyletter(v,d)
    j('iterate')
    L('escaped');A(0xae,'iter');A(0xbd,'palette');E(0x60)
    api.bind(a,BUF,84,'vga_gfx_probe','vga_gfx_open','vga_gfx_close','vga_tile_row')
    for name,data in messages.items():L(name);E(*data)
    for name in ('col','row','cx','cxhi','cy','cyhi','zx','zy','iter','xx','xxhi',
                 'yy','yyhi','nx','nxhi','ny','nyhi','tick','tmp'):
        L(name);E(0)
    L('palette');E(*PALETTE)
    for name,vals in [('sq',[((i if i<128 else i-256)**2)//64 for i in range(256)]),
                      ('sum',[((i-256)**2)//64 for i in range(512)]),
                      ('row',[i*8 for i in range(60)])]:
        for shift,suffix in [(0,'lo'),(8,'hi')]:
            L(name+suffix);E(*[(v>>shift)&255 for v in vals])
    code=a.finish()
    assert BASE+len(code)<BUF
    xex=b'\xff\xff'+seg(BASE,code)+seg(0x2e0,bytes([BASE&255,BASE>>8]))
    return (xex,dict(a.labels)) if return_labels else xex

def generate(out=DEMO,check=False):
    source=basic()
    assert all(len(line)<110 for line in source.splitlines())
    for name,data in [('MANDEL.LST',source.replace('\n','\x9b').encode('latin1')),
                      ('mandel.bas.txt',source.encode()),('MANDEL.COM',native())]:
        p=out/name
        if check:assert p.read_bytes()==data,name
        else:p.write_bytes(data)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=DEMO)
    p.add_argument('--check',action='store_true');args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True);generate(args.out,args.check)
