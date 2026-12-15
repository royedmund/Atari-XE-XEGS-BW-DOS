#!/usr/bin/env python3
"""JUKEBOX V0.1: native Atari ANTIC 4 UI for the Pico SD MIDI player."""
import argparse
from pathlib import Path
from asm6502 import ASM, seg

BASE=0x4000
SCREEN=0x8000
DL=0x8400
FONT=0x8800
CACHE=0x9000
BUF=0x7000
CH=0x02fc
RTC=0x14

# 3x5 glyphs in a 4x8 multicolour character cell. 11 selects PF2/PF3.
GLYPHS={
'A':'25755','B':'65656','C':'34443','D':'65556','E':'74647',
'F':'74644','G':'34553','H':'55755','I':'72227','J':'11152',
'K':'55655','L':'44447','M':'77555','N':'57555','O':'25552',
'P':'65644','Q':'25573','R':'65655','S':'34216','T':'72222',
'U':'55557','V':'55552','W':'55577','X':'55255','Y':'55222',
'Z':'71247','0':'75557','1':'26227','2':'61247','3':'61216',
'4':'55711','5':'74616','6':'34652','7':'71111','8':'25252',
'9':'25616','?':'61202','-':'00700','_':'00007','.':'00002',
':':'02020','/':'11244','>':'42124','<':'12421','+':'02720',
'!':'22202','(':'24442',')':'21112','&':'25253','~':'03500',
'#':'57575','=':'07070','*':'05250','[':'64446',']':'31113',
"'":'22000',',':'00024','@':'25743','%':'51245',
}
def font():
    f=bytearray(1024)
    for c,rows in GLYPHS.items():
        for y,p in enumerate(rows,1):
            v=int(p)
            f[(ord(c)-32)*8+y]=sum(3<<(6-2*x) for x in range(3) if v&(4>>x))
    for k,v in enumerate((0x54,0xa8,0xfc),64):
        f[k*8:k*8+8]=bytes([v]*8)
    return bytes(f)

def build():
    a=ASM(BASE); L=a.label; E=a.e; A=a.a; I=a.i
    serial=0
    def R(op,target):
        nonlocal serial
        serial+=1; s='br'+str(serial)
        a.r({0xf0:0xd0,0xd0:0xf0,0x90:0xb0,0xb0:0x90}[op],s)
        A(0x4c,target); L(s)
    def setb(p,v): I(0xa9,v); A(0x8d,p)
    def load(p,d=0): A(0xad,p,d)
    def store(p,d=0): A(0x8d,p,d)
    def jsr(p): A(0x20,p)
    def jmp(p): A(0x4c,p)
    def txt(row,col,s):
        assert col+len(s)<=40,(row,col,s)
        for i,c in enumerate(s): setb(SCREEN+row*40+col+i,ord(c)-32)
    def cmd(command,aux=0):
        I(0xa2,aux); I(0xa9,ord(command)); jsr('sio')
    def check():
        I(0xc9,1); R(0xd0,'fatal')
    def request():
        setb('intent',1);setb('pending',1);cmd('X');check()
    regs=[0x22f,0x230,0x231,0x2f3,0x2f4,0x2c4,0x2c5,0x2c6,0x2c7,0x2c8]
    L('start');E(0xd8)
    for i,p in enumerate(regs):load(p);store('saved',i)
    setb(0x22f,0);jsr('frame')
    for p,v in [(0x230,DL&255),(0x231,DL>>8),(0x2f3,2),(0x2f4,FONT>>8),
                (0x2c4,0xc8),(0x2c5,0x36),(0x2c6,0x9e),(0x2c7,0x1e),
                (0x2c8,0),(0x22f,0x22)]:setb(p,v)
    I(0xa2,0);I(0xa9,0);L('clear')
    for p in range(0,1024,256):A(0x9d,SCREEN+p)
    E(0xe8);R(0xd0,'clear')
    for row,col,s in [(0,1,'PICO MIDI JUKEBOX V0.1'),(1,1,'16 CHANNELS      SD /MIDI'),
        (3,1,'MIDI ACTIVITY'),(3,19,'TRACK LIST'),(13,1,'123456789ABCDEFG'),
        (15,1,'TRACK:'),(16,1,'STATE:'),(17,1,'RANDOM: OFF'),(18,1,'LOOP:   OFF'),
        (19,1,'LIBRARY:'),(21,1,'P PLAY   SPACE STOP   N NEXT'),
        (22,1,'B PREV   R RANDOM     L LOOP'),(23,1,'ESC EXIT     > SELECTED TRACK')]:txt(row,col,s)
    setb(CH,255);setb('intent',0);setb('pending',0);setb('random',0);setb('loopflag',0)
    setb('selected',0);setb('pos',0)
    cmd('V');check()
    # Do not take over a player that is already active.
    load(BUF+4);I(0xc9,3);R(0xf0,'busy')
    load(BUF+7);I(0xc9,2);R(0xf0,'busy')
    cmd('D');check();load(BUF+4);R(0xd0,'direrror')
    load(BUF+5);I(0xc9,65);R(0xb0,'fatal');store('count')
    load(BUF+7);R(0xf0,'no_more');txt(19,14,'+')
    L('no_more');load('count');jsr('decimal');store(SCREEN+19*40+13);E(0x8a);store(SCREEN+19*40+12)
    L('dir_count');load('count');R(0xf0,'empty')
    setb('fetch',0)
    L('fetch_loop');load('fetch');E(0xaa,0xe8);I(0xa9,ord('D'));jsr('sio');check()
    load(BUF+4);R(0xd0,'direrror')
    load('fetch');E(0xaa);E(0x8a);A(0x9d,'order')
    A(0xbd,'cachelo');store('cache_write',1);A(0xbd,'cachehi');store('cache_write',2)
    I(0xa2,0);L('copy_name');A(0xbd,BUF+8);jsr('char')
    L('cache_write');A(0x9d,CACHE);E(0xe8);I(0xe0,20);R(0xd0,'copy_name')
    A(0xee,'fetch');load('fetch');A(0xcd,'count');R(0x90,'fetch_loop')
    jsr('list');jmp('main')
    L('busy');txt(16,7,'BUSY    ');jmp('wait_exit')
    L('empty');txt(16,7,'NO MIDI ');jmp('wait_exit')
    L('direrror');txt(16,7,'DIR ERR ');jmp('wait_exit')
    L('main');load(CH);I(0xc9,255);R(0xf0,'poll')
    E(0x48);setb(CH,255);E(0x68)
    for key,target in [(28,'exit'),(10,'playkey'),(33,'stopkey'),(35,'nextkey'),
                       (21,'prevkey'),(40,'randomkey'),(0,'loopkey')]:
        I(0xc9,key);R(0xf0,target)
    jmp('poll')
    L('playkey');load('intent');R(0xd0,'poll');request();jmp('poll')
    L('stopkey');setb('intent',0);setb('pending',0);cmd('X');check();jmp('poll')
    L('nextkey');jsr('next_manual');jmp('change')
    L('prevkey');load('pos');R(0xd0,'dec_pos');load('count');store('pos')
    L('dec_pos');A(0xce,'pos');jsr('choose');jmp('change')
    L('change');jsr('list');load('intent');R(0xf0,'poll');request();jmp('poll')
    L('randomkey');load('random');I(0x49,1);store('random');R(0xf0,'sequential')
    jsr('shuffle');txt(17,9,'ON ');jmp('poll')
    L('sequential');I(0xa2,0);L('seqfill');E(0x8a);A(0x9d,'order');E(0xe8);A(0xec,'count');R(0x90,'seqfill')
    load('selected');store('pos');txt(17,9,'OFF');jmp('poll')
    L('loopkey');load('loopflag');I(0x49,1);store('loopflag');R(0xf0,'loopoff')
    txt(18,9,'ON ');jmp('poll')
    L('loopoff');txt(18,9,'OFF');jmp('poll')
    L('poll');cmd('V');check()
    load(BUF+4);I(0xc9,7);R(0xb0,'fatal')
    jsr('visual');jsr('status')
    load('intent');R(0xf0,'idle')
    load('pending');I(0xc9,1);R(0xf0,'need_select')
    I(0xc9,2);R(0xf0,'need_start')
    load(BUF+4);I(0xc9,6);R(0xf0,'songerr')
    I(0xc9,4);R(0xd0,'idle')
    load(BUF+7);I(0xc9,3);R(0xd0,'idle')
    load('pos');E(0x18);I(0x69,1);A(0xcd,'count');R(0x90,'auto_next')
    load('loopflag');R(0xd0,'auto_next')
    setb('intent',0);setb('pending',0);jmp('idle')
    L('auto_next');jsr('next_manual');jsr('list');setb('pending',1);jmp('idle')
    L('need_select');load(BUF+7);I(0xc9,2);R(0xf0,'idle')
    load(BUF+4);I(0xc9,1);R(0xf0,'idle');I(0xc9,3);R(0xf0,'idle')
    load('selected');E(0xaa,0xe8);I(0xa9,ord('N'));jsr('sio');check()
    setb('pending',2);jmp('idle')
    L('need_start');load(BUF+4);I(0xc9,6);R(0xf0,'songerr')
    I(0xc9,2);R(0xd0,'idle')
    load(BUF+7);I(0xc9,1);R(0xf0,'start_song');I(0xc9,3);R(0xd0,'idle')
    L('start_song');cmd('P');check();load(BUF+4);I(0xc9,3);R(0xf0,'started')
    I(0xc9,4);R(0xf0,'started');jmp('songerr')
    L('started');setb('pending',0);jmp('idle')
    L('songerr');setb('intent',0);setb('pending',0);txt(16,7,'ERROR   ')
    L('idle');jsr('frame');jmp('main')
    L('next_manual');A(0xee,'pos');load('pos');A(0xcd,'count');R(0x90,'choose');setb('pos',0)
    L('choose');A(0xae,'pos');A(0xbd,'order');store('selected');E(0x60)
    # Shuffle future tracks once, preserving the currently selected item first.
    L('shuffle');I(0xa2,0);L('fill');E(0x8a);A(0x9d,'order');E(0xe8);A(0xec,'count');R(0x90,'fill')
    A(0xae,'selected');I(0xa9,0);A(0x9d,'order');load('selected');store('order')
    setb('pos',0);load('count');E(0x38);I(0xe9,1);store('i')
    L('shuffle_loop');load('i');I(0xc9,2);R(0x90,'shuffle_end')
    load(0xd20a);L('reduce');A(0xcd,'i');R(0x90,'reduced');E(0x38);A(0xed,'i');jmp('reduce')
    L('reduced');E(0xaa,0xe8);A(0xbd,'order');E(0x48);A(0xac,'i');A(0xb9,'order');A(0x9d,'order');E(0x68);A(0x99,'order')
    A(0xce,'i');jmp('shuffle_loop');L('shuffle_end');E(0x60)
    # Fixed 16-row page, selected filename highlighted via ANTIC 4 colour bit.
    L('list');load('selected');I(0x29,0xf0);store('page')
    setb('row',0)
    L('list_row');load('row');E(0xaa);A(0xbd,'rowlo');store('marker_write',1);store('list_write',1)
    A(0xbd,'rowhi');store('marker_write',2);store('list_write',2)
    # list_write starts one column after the marker, no page carry lost.
    A(0xee,'list_write',1);R(0xd0,'dest_ok');A(0xee,'list_write',2)
    L('dest_ok');load('page');E(0x18);A(0x6d,'row');E(0xaa)
    I(0xa9,0);store('hilite');I(0xa9,0);A(0xec,'selected');R(0xd0,'marker')
    setb('hilite',128);I(0xa9,ord('>')-32+128)
    L('marker');L('marker_write');A(0x8d,SCREEN)
    A(0xec,'count');R(0xb0,'blankrow')
    A(0xbd,'cachelo');store('list_read',1);A(0xbd,'cachehi');store('list_read',2)
    setb('row_valid',1);jmp('copyrow')
    L('blankrow');setb('row_valid',0)
    L('copyrow');I(0xa0,0);L('copychar');load('row_valid');R(0xf0,'blankchar')
    L('list_read');A(0xb9,CACHE);A(0x0d,'hilite');jmp('writechar')
    L('blankchar');I(0xa9,0)
    L('writechar');L('list_write');A(0x99,SCREEN);E(0xc8);I(0xc0,20);R(0xd0,'copychar')
    A(0xee,'row');load('row');I(0xc9,16);R(0x90,'list_row')
    load('selected');E(0x18);I(0x69,1);jsr('decimal');store(SCREEN+15*40+9);E(0x8a);store(SCREEN+15*40+8)
    E(0x60)
    # Note-on peaks are interval samples from actual USB MIDI transmission.
    L('visual')
    for ch in range(16):
        load(BUF+4);I(0xc9,3);R(0xd0,'decay'+str(ch))
        load(BUF+9+ch*3);R(0xf0,'decay'+str(ch))
        E(0x4a,0x4a,0x4a,0x4a,0x18);I(0x69,1);A(0xcd,'levels',ch);R(0xb0,'level'+str(ch))
        L('decay'+str(ch));load('levels',ch);R(0xf0,'level'+str(ch));E(0x38);I(0xe9,1)
        L('level'+str(ch));store('levels',ch)
        for h in range(1,9):
            load('levels',ch);I(0xc9,h);R(0x90,f'bar_empty_{ch}_{h}')
            I(0xa9,64 if h<=3 else 65 if h<=6 else 66+128);jmp(f'bar_store_{ch}_{h}')
            L(f'bar_empty_{ch}_{h}');I(0xa9,0)
            L(f'bar_store_{ch}_{h}');store(SCREEN+(13-h)*40+1+ch)
    E(0x60)
    L('status');load(BUF+4);E(0x0a,0x0a,0x0a,0xaa)
    for i in range(8):A(0xbd,'states',i);store(SCREEN+16*40+7+i)
    load(BUF+5);jsr('hex');store(SCREEN+16*40+17);E(0x8a);store(SCREEN+16*40+16)
    E(0x60)
    L('fatal');txt(16,7,'SIO ERR ');cmd('X');jmp('wait_exit')
    L('exit');cmd('X');I(0xc9,1);R(0xf0,'restore');txt(16,7,'STOP ERR');jmp('wait_exit')
    L('wait_exit');setb(CH,255);L('wait_key');jsr('frame');load(CH);I(0xc9,28);R(0xd0,'wait_key')
    L('restore');setb(0x22f,0);jsr('frame')
    for i,p in enumerate(regs[1:],1):load('saved',i);store(p)
    load('saved');store(0x22f);setb(CH,255);jsr('frame');E(0x60)
    L('frame');load(RTC);L('frame_wait');A(0xcd,RTC);R(0xf0,'frame_wait');E(0x60)
    L('char');I(0xc9,97);R(0x90,'char_range');I(0xc9,123);R(0xb0,'char_range');I(0x29,0xdf)
    L('char_range');I(0xc9,32);R(0x90,'char_blank');I(0xc9,96);R(0xb0,'char_unknown')
    E(0x38);I(0xe9,32);E(0x60)
    L('char_blank');I(0xa9,0);E(0x60)
    L('char_unknown');I(0xa9,ord('?')-32);E(0x60)
    L('decimal');I(0xa2,16);L('dec_loop');I(0xc9,10);R(0x90,'dec_done');E(0x38);I(0xe9,10);E(0xe8);jmp('dec_loop');L('dec_done');E(0x18);I(0x69,16);E(0x60)
    L('hex');store('tmp');E(0x4a,0x4a,0x4a,0x4a,0xaa);A(0xbd,'hexdata');E(0xaa);load('tmp');I(0x29,15);E(0xa8);A(0xb9,'hexdata');E(0x60)
    # A command, X AUX1. Validate complete response and protocol magic.
    L('sio');store(0x302);A(0x8e,0x30a);store('command')
    I(0xc9,ord('D'));R(0xf0,'dirlen');I(0xc9,ord('V'));R(0xf0,'peaklen')
    I(0xa9,8);jmp('lenok');L('dirlen');I(0xa9,40);jmp('lenok');L('peaklen');I(0xa9,56)
    L('lenok');store(0x308)
    for p,v in [(0x300,0x6d),(0x301,1),(0x303,0x40),(0x304,BUF&255),(0x305,BUF>>8),(0x306,4),(0x307,0),(0x309,0),(0x30b,0)]:setb(p,v)
    jsr(0xe459);E(0xd8);load(0x303);I(0xc9,1);R(0xd0,'bad')
    load('command');I(0xc9,ord('D'));R(0xf0,'magic_dir');I(0xc9,ord('V'));R(0xf0,'magic_peak')
    for name,magic in [('magic_play',b'PLAY'),('magic_dir',b'DIR!'),('magic_peak',b'TRK!')]:
        L(name)
        for i,c in enumerate(magic):load(BUF+i);I(0xc9,c);R(0xd0,'bad')
        I(0xa9,1);E(0x60)
    L('bad');I(0xa9,0);E(0x60)
    for name in ['intent','pending','random','loopflag','selected','pos','count','fetch','i','page','row','hilite','row_valid','tmp','command']:
        L(name);E(0)
    for name,n in [('saved',len(regs)),('levels',16),('order',64)]:L(name);E(*([0]*n))
    L('hexdata');E(*(ord(c)-32 for c in '0123456789ABCDEF'))
    L('states')
    for state in ['IDLE','LOADING','LOADED','PLAYING','DONE','STOPPED','ERROR']:E(*(ord(c)-32 for c in state.ljust(8)))
    for name,values in [('cachelo',[(CACHE+i*32)&255 for i in range(64)]),
                        ('cachehi',[(CACHE+i*32)>>8 for i in range(64)]),
                        ('rowlo',[(SCREEN+(4+i)*40+19)&255 for i in range(16)]),
                        ('rowhi',[(SCREEN+(4+i)*40+19)>>8 for i in range(16)])]:
        L(name);E(*values)
    code=a.finish();assert BASE+len(code)<=BUF,hex(BASE+len(code))
    dl=bytes([0x70]*3+[0x44,SCREEN&255,SCREEN>>8]+[4]*23+[0x41,DL&255,DL>>8])
    return b'\xff\xff'+seg(BASE,code)+seg(BUF,bytes(56))+seg(SCREEN,bytes(1024))+seg(DL,dl)+seg(FONT,font())+seg(CACHE,bytes(2048))+seg(0x2e0,bytes([BASE&255,BASE>>8])),a.labels

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output',type=Path,nargs='?',default=Path('JUKEBOX.XEX'));args=p.parse_args()
    data,_=build();args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_bytes(data);print(args.output,len(data))
