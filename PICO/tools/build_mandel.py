"""Generate both GFX1 Mandelbrot clients; Atari computes, Pico draws rows."""
from pathlib import Path
from asm6502 import ASM, seg
import pico_protocol as api
import argparse
ROOT=Path(__file__).resolve().parents[1]
DEMO=ROOT/'atari/demos/mandelbrot'
BASE,BUF=0x4000,0x6000
# Seven non-black colours, repeated for higher iteration counts.
PALETTE=[0]+[api.rgb111(c) for c in (4,6,2,3,1,5,7,5)*3]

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
11 REM THE ATARI CALCULATES THE COLOURS.
12 REM THE PICO DRAWS ONE BAND AT A TIME.
13 REM FIRST READ LINES 20 TO 700.
14 REM 7900 IS THE COLOUR TABLE.
15 REM 8000 ON IS REUSABLE PICO BUS CODE.
16 REM SET UP THE BUFFER B AND THE USR CODE ONCE.
20 GOSUB 8000
22 REM PA(I) IS THE COLOUR FOR ESCAPE AFTER I STEPS.
24 REM RESTORE POINTS READ BACK TO THE PALETTE.
26 REM ARRAY INDEX ZERO IS A VALID ENTRY IN ATARI BASIC.
30 DIM PA(24):RESTORE 7900
40 FOR K=0 TO 24:READ PA(K):NEXT K
42 REM DX=2 DRAWS 40 BY 30 LARGE BLOCKS.
44 REM DX=1 DRAWS 80 BY 60 SMALL BLOCKS.
46 REM USE ONLY 1 OR 2 SO EVERY ROW IS COMPLETELY FILLED.
50 DX=2:REM SET DX=1 FOR 80X60 FULL DETAIL
52 REM STEP 1 - ASK WHETHER THE VGA SCREEN IS FREE.
54 REM SET OP TO THE REQUEST NUMBER. GOSUB 8500 SENDS IT.
56 REM EACH CALL RETURNS A STATUS IN ST. ONE MEANS OK.
60 PRINT "PICO / VGA8 MANDELBROT"
70 PRINT "SELECT TO EXIT":OP=100:GOSUB 8500
80 IF ST<>1 THEN PRINT "CHECK VGA FW 0.7.41":END
82 REM B IS THE ADDRESS OF THE FIRST BYTE IN B$.
84 REM BYTE 5 OF A GOOD REPLY IS 1 IF GFX IS ALREADY OPEN.
86 REM LEAVE AN EXISTING PICTURE ALONE.
90 IF PEEK(B+5)<>0 THEN PRINT "VGA GFX BUSY":END
92 REM OP 101 OPENS OUR SCREEN. CHECK ST AND BYTE 5.
94 REM TRAP ROUTES BASIC ERRORS TO THE CLEANUP AT 700.
100 OP=101:TRAP 700:GOSUB 8500
110 IF ST<>1 OR PEEK(B+5)<>1 THEN GOTO 700
112 REM STEP 2 - VISIT ONE SAMPLE AT A TIME.
114 REM MX GOES ACROSS. MY GOES DOWN. BOTH START AT ZERO.
116 REM THE BASE GRID HAS 80 COLUMNS AND 60 ROWS.
118 REM A BASE CELL COVERS 8 BY 8 VGA PIXELS.
120 FOR MY=0 TO 59 STEP DX
122 REM CX AND CY LOCATE ONE POINT IN THE MANDELBROT SET TEST.
124 REM USE INTEGERS IN UNITS OF 1/64. SO 64 MEANS 1.
126 REM CY STARTS AT -90/64 AND MOVES BY 3/64 PER GRID ROW.
130 CY=-90+3*MY
132 REM CX STARTS AT -160/64. DX SKIPS SAMPLES IN PREVIEW.
140 FOR MX=0 TO 79 STEP DX
142 REM Z IS A MOVING POINT. ZX AND ZY ARE ITS TWO PARTS.
144 REM START Z AT ZERO FOR EACH NEW C. IT COUNTS UPDATES.
150 CX=-160+3*MX:ZX=0:ZY=0:IT=0
152 REM STEP 3 - REPEAT Z SQUARED PLUS C.
154 REM SQUARING SCALES BY 64 TWICE. DIVIDE ONCE TO UNDO THAT.
156 REM INT DROPS THE FRACTION TO MATCH THE 6502 TABLES.
160 XX=INT(ZX*ZX/64):YY=INT(ZY*ZY/64)
162 REM OUTSIDE RADIUS 2 THE POINT ESCAPES.
164 REM THE SQUARED LIMIT IS 2*2*64 OR 256.
170 IF XX+YY>=256 THEN GOTO 240
172 REM STILL HERE AFTER 24 UPDATES? PAINT IT BLACK.
174 REM THIS IS A TIME LIMIT. IT DOES NOT PROVE MEMBERSHIP.
180 IF IT=24 THEN CC=0:GOTO 250
182 REM KEEP THE NEW X IN ZZ UNTIL WE FINISH USING OLD X.
184 REM NEW X IS CX PLUS X SQUARED MINUS Y SQUARED.
190 IT=IT+1:ZZ=CX+XX-YY
192 REM NEW Y IS CY PLUS TWICE X TIMES Y.
194 REM USE (X+Y) SQUARED MINUS BOTH SQUARES TO GET 2XY.
196 REM ROUND EACH SQUARE AS ABOVE. THEN INSTALL NEW X.
200 ZY=CY+INT((ZX+ZY)*(ZX+ZY)/64)-XX-YY:ZX=ZZ
202 REM MATCH THE SIGNED BYTE LIMITS OF THE FAST VERSION.
204 REM A VALUE OUTSIDE -128 TO 127 GETS AN ESCAPE COLOUR.
210 IF ZX<-128 OR ZX>127 OR ZY<-128 OR ZY>127 THEN GOTO 240
212 REM OTHERWISE TEST THE NEW Z AGAIN. C STAYS FIXED.
220 GOTO 160
230 REM ESCAPE - THE NUMBER OF UPDATES CHOOSES THE COLOUR.
240 CC=PA(IT)
242 REM STEP 4 - STORE COLOUR BYTES AFTER THE 4 BYTE HEADER.
244 REM B+4 IS THE FIRST COLUMN. B+83 IS THE LAST.
246 REM DX=2 COPIES THE COLOUR INTO TWO ADJACENT COLUMNS.
250 FOR K=0 TO DX-1:POKE B+4+MX+K,CC:NEXT K
252 REM SELECT IS BIT 1 OF CONSOLE REGISTER 53279.
254 REM THE TWO INT TERMS ISOLATE THAT BIT. ZERO MEANS PRESSED.
260 IF INT(PEEK(53279)/2)-2*INT(PEEK(53279)/4)=0 THEN GOTO 600
270 NEXT MX
272 REM STEP 5 - COMPLETE THE HEADER AND SEND THE WHOLE BAND.
274 REM NN IS THE TOP SCAN LINE. SEND LOW BYTE THEN HIGH BYTE.
276 REM EXAMPLE - MY=32 GIVES NN=256. THE BYTES ARE 0 AND 1.
280 NN=8*MY:POKE B,NN-256*INT(NN/256):POKE B+1,INT(NN/256)
282 REM B+2 IS BAND HEIGHT IN PIXELS. B+3 MUST STAY ZERO.
284 REM 30 BANDS OF 16 OR 60 BANDS OF 8 BOTH FILL 480 LINES.
290 POKE B+2,8*DX:POKE B+3,0
292 REM OP 110 SENDS ALL 84 BYTES IN ONE SIO WRITE.
300 OP=110:GOSUB 8500:IF ST<>1 THEN GOTO 700
302 REM NEXT MY STARTS A NEW BAND AND REUSES THE SAME BUFFER.
310 NEXT MY
312 REM STEP 6 - KEEP THE FINISHED PICTURE UNTIL SELECT.
320 PRINT "DONE - SELECT TO EXIT"
322 REM MEMORY 20 IS A FRAME COUNTER THAT WRAPS AT 256.
330 TK=PEEK(20)
340 IF INT(PEEK(53279)/2)-2*INT(PEEK(53279)/4)=0 THEN GOTO 600
342 REM ADD 256 IF THE CLOCK WRAPPED SINCE WE SAVED TK.
350 TT=PEEK(20)-TK:IF TT<0 THEN TT=TT+256
360 IF TT<50 THEN GOTO 340
362 REM EVERY 50 TICKS PROBE AGAIN TO KEEP THE DISPLAY OPEN.
364 REM THIS REPLACES SOME BUFFER BYTES AFTER DRAWING IS DONE.
370 OP=100:GOSUB 8500:IF ST<>1 OR PEEK(B+5)<>1 THEN GOTO 700
380 GOTO 330
590 REM SELECT - DISABLE THE TRAP AND RELEASE VGA WITH OP 102.
600 TRAP 40000:OP=102:GOSUB 8500:END
690 REM ERROR - PRINT ST BEFORE CLOSE REPLACES IT.
692 REM ST DESCRIBES THE LAST BUS CALL. BASIC CAN ALSO TRAP HERE.
700 TRAP 40000:PRINT "VGA GFX ERROR ";ST:OP=102:GOSUB 8500:END
7800 REM PALETTE - EACH DATA VALUE IS ONE PICO COLOUR BYTE.
7810 REM ENTRY ZERO IS BLACK. THE NEXT EIGHT REPEAT THREE TIMES.
7820 REM BLUE CYAN GREEN YELLOW RED MAGENTA WHITE MAGENTA.
7830 REM CHANGE THE FIRST 192 ON LINE 7900 TO 7 FOR RED.
7840 REM KEEP ALL 25 VALUES. THE INDEX CAN REACH 24.
'''
    data=''.join(f'{7900+i} DATA '+','.join(map(str,PALETTE[i:i+10]))+'\n' for i in range(0,len(PALETTE),10))
    # Interleave the explanations without moving any RESTORE or GOTO target.
    notes='''7950 REM LIBRARY - COPY FROM HERE TO THE END FOR ANOTHER PROGRAM.
7960 REM CALL 8000 ONCE. THEN SET OP AND CALL 8500 AS NEEDED.
7970 REM C$ HOLDS 6502 CODE. B$ HOLDS REQUESTS AND REPLIES.
7980 REM D$ IS A TABLE OF INSTRUCTIONS FOR EACH BUS OPERATION.
8005 REM READ THE USR ROUTINE FROM DATA AND STORE ONE BYTE AT A TIME.
8025 REM RESERVE 130 BYTES. SET B TO THEIR ADDRESS AND CLEAR THEM.
8031 REM EACH OP HAS 14 BYTES AT DP+14*OP. ZERO MEANS UNUSED.
8035 REM LOAD ONE RECORD PER ID. ID ZERO ENDS THE TABLE.
8037 REM READ 7 FIXED FIELDS THEN ML EXPECTED REPLY BYTES.
8044 REM THE FULL SDK ALSO LOADS A CLOCK ROUTINE FOR OP 78.
8045 REM IT IS NEVER CALLED BY THIS DEMO. NO NETWORK IS NEEDED.
8046 REM TC IS A PAGE BOUNDARY. 8052 ADJUSTS INTERNAL ADDRESSES.
8053 REM AL AND AH ARE OPTIONAL ARGUMENTS. TG IS A NETWORK TAG.
8400 REM BUS DISPATCH - ST STARTS AT ZERO TO FLAG INVALID INPUT.
8405 REM OP 78 AND THE FILE LIMITS BELOW ARE FOR OTHER PROGRAMS.
8511 REM FIND THE COMMAND FOR OP. RETURN IF ITS SLOT IS EMPTY.
8513 REM DR IS DIRECTION. NB IS BYTE COUNT. TM IS TIMEOUT.
8515 REM LO AND HI ARE AUXILIARY BYTES. ML IS THE SIGNATURE LENGTH.
8520 REM REPLACE PLACEHOLDERS ONLY FOR CALLS THAT NEED ARGUMENTS.
8548 REM USR CALLS THE 6502 CODE IN C$ WITH SIX NUMBERS.
8549 REM IT FILLS THE ATARI DEVICE CONTROL BLOCK AND CALLS SIO.
8553 REM THE OS RETURNS STATUS IN ST. ONLY 1 MEANS SUCCESS.
8558 REM COMPARE THE REPLY PREFIX WITH THE TABLE AT P+7.
8559 REM FOR GRAPHICS CONTROL THIS IS GFX1 AND VERSION 1.
8575 REM EXTRA CHECKS BELOW APPLY TO OTHER PICO SERVICES.
8600 REM CLOCK ONLY - OP 78 RUNS THE OPTIONAL TIME ROUTINE.
8900 REM MACHINE CODE FOR USR. KEEP THESE BYTES IN ORDER.
8910 REM THE ANNOTATED LISTING SHOWS HOW THE STACK IS READ.
8920 REM THE FIRST 216 IS CLD. 104 IS PLA. THE LAST 96 IS RTS.
9900 REM RECORDS - ID,COMMAND,DIRECTION,LENGTH,TIMEOUT,LO,HI,ML.
9910 REM ML BYTES FOLLOW WHEN A REPLY SIGNATURE IS EXPECTED.
9920 REM THE DEMO ONLY USES IDS 100,101,102 AND 110.
10995 REM CONTROL - COMMAND 116 READS 12 BYTES FOR PROBE,OPEN,CLOSE.
11095 REM TILE ROW - COMMAND 117 WITH AUX 7 WRITES 84 BYTES.
19980 REM ZERO ID ENDS THE RECORDS. CLOCK MACHINE CODE FOLLOWS.
21990 REM CLOCK RELOCATION OFFSETS FOR LINE 8052.'''
    library=[line for line in api.basic().splitlines() if int(line.split()[0])>=8000]
    lines=(body+data+notes).splitlines()+library
    numbers=[int(line.split()[0]) for line in lines]
    assert len(numbers)==len(set(numbers)), 'A REM collides with a program line'
    return '\n'.join(sorted(lines,key=lambda line:int(line.split()[0])))+'\n'

def native(return_labels=False):
    # Python runs on the development PC. The instructions it emits run on the Atari.
    # See MANDEL.6502.txt for the matching addresses, bytes and mnemonics.
    # E emits raw bytes. L names the current address. I emits an immediate
    # instruction, A an absolute address and R a short relative branch.
    # Example: I(0xa9,8) is LDA #8. A(0x8d,BUF+2) is STA $6002.
    a=ASM(BASE)
    E,L,I,A,R=a.e,a.label,a.i,a.a,a.r
    def put(p,v):I(0xa9,v);A(0x8d,p)
    def js(p):A(0x20,p)
    def j(p):A(0x4c,p)
    # Each conditional branch reaches only -128..127 bytes. Invert its
    # condition with XOR $20 and skip a three-byte JMP if it is false.
    def far(op,p):E(op^0x20,3);j(p)
    def word(p,v):put(p,v&255);put(p+'hi',v>>8&255)
    def copyletter(p,q):A(0xad,p);A(0x8d,q)
    # CIO put-record on the Atari display. IOCB 0 starts at $0340.
    # Store the message address and byte count, then call CIOV ($E456).
    def msg(name):
        a.lo(0xa9,name);A(0x8d,0x344);a.lo(0xa9,name,True);A(0x8d,0x345)
        I(0xa9,len(messages[name]));A(0x8d,0x348);put(0x349,0)
        put(0x342,9);I(0xa2,0);js(0xe456)
    messages={'title':b'\x9bPICO / VGA8 MANDELBROT\x9b6502 Q6 - SELECT TO EXIT\x9b',
              'done':b'\x9bDONE - SELECT TO EXIT\x9b',
              'error':b'\x9bGFX1 ERROR / RUN VGA8DIAG\x9b'}
    # BASIC 60-110. PROBE is passive. If another client owns the screen,
    # return without closing it. Once OPEN has been attempted, a lost reply
    # may hide a successful open, so the failure path attempts CLOSE.
    L('main');E(0xd8);msg('title')
    js('api_vga_gfx_probe');far(0xf0,'unavailable')
    A(0xad,BUF+5);far(0xd0,'unavailable')
    js('api_vga_gfx_open');far(0xf0,'failed')
    A(0xad,BUF+5);I(0xc9,1);far(0xd0,'failed')
    # BASIC 120-260 at DX=1. Each row starts at CX=-160. Bit 1 of
    # CONSOL ($D01F) is low while SELECT is pressed. escape returns
    # the colour in A. Store it at header+4+column using STA absolute,X.
    put('row',0);word('cy',-90)
    L('row_loop');put('col',0);word('cx',-160)
    L('col_loop');A(0xad,0xd01f);I(0x29,2);far(0xf0,'exit')
    js('escape');A(0xae,'col');A(0x9d,BUF+4)
    # CX is a signed 16-bit coordinate; add 3 each sample.
    E(0x18);A(0xad,'cx');I(0x69,3);A(0x8d,'cx')
    A(0xad,'cxhi');I(0x69,0);A(0x8d,'cxhi')
    A(0xee,'col');A(0xad,'col');I(0xc9,80);R(0xd0,'col_loop')
    # Packet [y little endian, height, reserved, 80 RGB332 colours].
    # BASIC 280-310. Both tables use the same row index. E.g. row 32
    # starts at scan line 256, so rowlo[32]=0 and rowhi[32]=1.
    A(0xae,'row');A(0xbd,'rowlo');A(0x8d,BUF);A(0xbd,'rowhi');A(0x8d,BUF+1)
    put(BUF+2,8);put(BUF+3,0);js('api_vga_tile_row');far(0xf0,'failed')
    E(0x18);A(0xad,'cy');I(0x69,3);A(0x8d,'cy')
    A(0xad,'cyhi');I(0x69,0);A(0x8d,'cyhi')
    A(0xee,'row');A(0xad,'row');I(0xc9,60);far(0xd0,'row_loop')
    # BASIC 320-380. Subtraction wraps modulo 256, just like line 350.
    # Probe after 50 video ticks. The reply overwrites the old packet,
    # which is safe now that the last band has been sent.
    msg('done');L('watch');copyletter(0x14,'tick')
    L('wait');A(0xad,0xd01f);I(0x29,2);R(0xf0,'exit')
    A(0xad,0x14);E(0x38);A(0xed,'tick');I(0xc9,50);R(0x90,'wait')
    js('api_vga_gfx_probe');R(0xf0,'failed');A(0xad,BUF+5);I(0xc9,1);R(0xf0,'watch')
    L('failed');js('api_vga_gfx_close')
    L('unavailable');msg('error');E(0x60)
    L('exit');js('api_vga_gfx_close');E(0x60)

    # A pixel is signed Q6. Squared Q6 values are looked up rather
    # than multiplying. (x+y)^2-x^2-y^2 gives the cross term.
    # BASIC 150-240. Inputs: signed words cx and cy. Output: A. X is
    # scratch. Variables zx and zy hold signed bytes in units of 1/64.
    # Reset them for every sample. A bounded orbit returns black.
    L('escape');put('zx',0);put('zy',0);put('iter',0)
    L('iterate')
    for v,s in [('zx','xx'),('zy','yy')]:
        A(0xae,v);A(0xbd,'sqlo');A(0x8d,s);A(0xbd,'sqhi');A(0x8d,s+'hi')
    # Throw away the low sum but keep carry. The high byte is nonzero
    # exactly when XX+YY >= 256, our scaled radius-squared threshold.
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
    # TAX keeps the low index in X and preserves the ninth bit in carry.
    # BCS uses it to select the second half of each 512-entry table.
    R(0xb0,'upper_sum')
    A(0xbd,'sumlo');A(0x8d,'ny');A(0xbd,'sumhi');j('sum_hi')
    L('upper_sum');A(0xbd,'sumlo',256);A(0x8d,'ny');A(0xbd,'sumhi',256)
    L('sum_hi');A(0x8d,'nyhi')
    # NY starts at the scaled square of (ZX+ZY). Add CY, subtract XX
    # and subtract YY. CLC starts each add. SEC starts each subtraction.
    # The low byte passes carry or borrow to the matching high byte.
    for v,op in [('cy',0x6d),('xx',0xed),('yy',0xed)]:
        E(0x18 if op==0x6d else 0x38)
        A(0xad,'ny');A(op,v);A(0x8d,'ny')
        A(0xad,'nyhi');A(op,v+'hi');A(0x8d,'nyhi')
    # A signed byte fits iff high equals sign extension of low.
    # Example: $FF80 is -128 and fits. $0080 is +128 and does not.
    # Storing only the low byte too early would turn +128 into -128.
    for v,d in [('nx','zx'),('ny','zy')]:
        A(0xad,v);R(0x30,v+'_negative')
        A(0xad,v+'hi');R(0xd0,'escaped');j(v+'_fits')
        L(v+'_negative');A(0xad,v+'hi');I(0xc9,255);R(0xd0,'escaped')
        L(v+'_fits');copyletter(v,d)
    j('iterate')
    L('escaped');A(0xae,'iter');A(0xbd,'palette');E(0x60)
    # Emit four native SIO wrappers. They place arguments directly in
    # the DCB at $0300, so MANDEL.COM never needs the BASIC USR bridge.
    api.bind(a,BUF,84,'vga_gfx_probe','vga_gfx_open','vga_gfx_close','vga_tile_row')
    for name,data in messages.items():L(name);E(*data)
    for name in ('col','row','cx','cxhi','cy','cyhi','zx','zy','iter','xx','xxhi',
                 'yy','yyhi','nx','nxhi','ny','nyhi','tick','tmp'):
        L(name);E(0)
    L('palette');E(*PALETTE)
    # Build tables once on the PC instead of multiplying on the 6502.
    # A byte pattern $C0 indexes -64. Its Q6 square is 64. The sum table
    # uses a bias of 256, so its entry 256 represents zero.
    for name,vals in [('sq',[((i if i<128 else i-256)**2)//64 for i in range(256)]),
                      ('sum',[((i-256)**2)//64 for i in range(512)]),
                      ('row',[i*8 for i in range(60)])]:
        for shift,suffix in [(0,'lo'),(8,'hi')]:
            L(name+suffix);E(*[(v>>shift)&255 for v in vals])
    code=a.finish()
    assert BASE+len(code)<BUF
    # A BW-DOS .COM contains Atari binary load segments. Put the code at
    # $4000 and a two-byte start address into RUNAD at $02E0.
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
