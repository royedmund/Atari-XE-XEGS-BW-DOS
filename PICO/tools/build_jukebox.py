"""JUKEBOX 2.3. Native 6502 player using PICO panel and SIO services."""
from pathlib import Path
import sys
import pico_bus as bus, pico_ui as ui, pico_panel as panel
from asm6502 import ASM,seg
from midi_profiles import load,record
SCREEN,DL,CH,RTC=0x8000,0x8400,0x2fc,20
BUF,PM,CACHE=0x7000,0x7800,0x9000
def bordered_display(p):
    # ANTIC F raster strips bridge the gaps between text rows. The frame
    # uses no display-list interrupts and lives outside the sprite data.
    import struct
    raw=bytearray(p.segments(DL))
    lo,hi=struct.unpack_from('<HH',raw)
    strips=bytearray(80)
    for i in (0,40):
        strips[i]=192;strips[i+39]=3
        strips[i+1]=31 if i else 24
        strips[i+18]=248 if i else 24
    strips[42:58]=bytes([255])*16
    y=0
    for offset in range(7,4+hi-lo+1-3,3):
        mode=raw[offset]
        if 39<=y<=105 and mode==0x4f:
            struct.pack_into('<H',raw,offset+1,0x8700+(40 if y in (39,105) else 0))
        y+=8 if mode==0x42 else 1
    assert y==192
    offset=0
    while offset<len(raw):
        start,end=struct.unpack_from('<HH',raw,offset)
        if start==0x8800:
            def glyph(code,rows):
                addr=offset+4+code*8
                raw[addr:addr+8]=bytes(rows)
            # 5x6 glyphs, one per channel in MIDI order 1..9 0 A..F.
            meters=[
                [4,12,4,4,4,14],[14,17,2,4,8,31],[30,1,14,1,1,30],
                [2,6,10,18,31,2],[31,16,30,1,1,30],[14,16,30,17,17,14],
                [31,1,2,4,8,8],[14,17,14,17,17,14],[14,17,17,15,1,14],
                [14,17,17,17,17,14],
                [14,17,17,31,17,17],[30,17,30,17,17,30],[15,16,16,16,16,15],
                [30,17,17,17,17,30],[31,16,30,16,16,31],[31,16,30,16,16,16]]
            for code,bits in enumerate(meters,82):
                glyph(code,[0]+[v<<1 for v in bits]+[0])
            arrow=[0,24,60,126,24,24,24,0]
            glyph(98,arrow);glyph(99,arrow[::-1])
            break
        offset+=5+end-start
    else:raise ValueError('Missing panel font')
    return bytes(raw)+seg(0x8700,strips)

def build(vga=False):
    if vga:import vgaplay as vg
    a=ASM(0x4000)
    L,E,A,I=a.label,a.e,a.a,a.i
    def ld(v):A(0xad,v)
    def st(v):A(0x8d,v)
    def put(v,n):I(0xa9,n);st(v)
    def call(v):A(0x20,v)
    def go(v):A(0x4c,v)
    def br(op,v):E(op^32,3);go(v)
    def eq(v):br(0xf0,v)
    def ne(v):br(0xd0,v)
    def case(n,v):I(0xc9,n);eq(v)
    def require():I(0xc9,1);ne('fault')
    def inc(v):A(0xee,v)
    def at(y,x):return SCREEN+40*y+x
    def ret():E(0x60)
    def status(s):
        txt(12,2,s.ljust(17))
        if vga and s in vg.STATES:
            put('state_v',vg.STATES.index(s))
    def checkdir():require();ld(BUF+4);ne('fault')
    def cmd(op,n=0):
        put('op',op);I(0xa9,n);call('catalog');checkdir()
    def toggle(v):ld(v);I(0x49,1);st(v)
    p=panel.Panel(a,SCREEN,((1,2),tuple(range(3,11)),(11,12,13),(14,15),(16,17,18)))
    txt=p.text
    screen=bytearray(1024)
    def line(y,x,s,hot=False):
        b=ui.options(s) if hot else ui.codes(s)
        assert x+len(b)<=39
        screen[40*y+x:40*y+x+len(b)]=b
    screen[:40]=bytes(c|128 for c in ui.title('MIDI JUKEBOX','2.3'))
    for row in p.rows:screen[40*row]=64;screen[40*row+39]=65
    line(1,2,'/MIDI')
    line(2,2,'OUTPUT')
    line(2,26,'RD-6 CH10 ON')
    line(3,3,'MIDI ACTIVITY')
    for y in range(4,11):screen[y*40+1]=screen[y*40+18]=66
    screen[402:418]=bytes(range(82,98))
    line(12,24,'--:-- / --:--')
    line(14,2,'RANDOM OFF    LOOP OFF    SKIP ON')
    line(15,2,'1 GAIA  2 SC55  3 FB01  4 EMT10  5 GM')
    line(16,2,'P PLAY  SPACE STOP   - PREV   = NEXT',True)
    for col,code in ((22,98),(31,99)):
        screen[16*40+col]=128|code
        screen[16*40+col+1]|=128
    line(17,2,'F FOLDERS   U UP   R RANDOM   L LOOP',True)
    line(18,2,'S SKIP      D DRUMS         ESC EXIT',True)
    regs=[0x22f,0x230,0x231,0x2f3,0x2f4,0x2c5,0x2c6,0x2c8,0x26f,*range(0x2c0,0x2c4)]
    if vga:
        regs.extend([0x2c4,0x2c7])
        screen[:40]=bytes(c|128 for c in ui.title('VGAPLAY / MIDI ACTIVITY','1.0'))
    L('start');E(0xd8);ld(0x22f);I(0x29,12);eq('setup');ret()
    L('setup')
    for i,v in enumerate(regs):ld(v);A(0x8d,'saved',i)
    put(0x22f,0);call('frame');put(0xd01d,0)
    for v,n in [(0x230,0),(0x231,DL>>8),(0x2f3,2),(0x2f4,0x88),*panel.PALETTE,(0x26f,1),(0xd407,PM>>8),(0xd01c,0),(CH,255)]:put(v,n)
    for k,c in enumerate([0xba,0x1e,0x3a,0x6c]):
        put(0x2c0+k,c);put(0xd000+k,57+16*k);put(0xd008+k,1)
    put(0xd01d,2);put(0x22f,58);call('frame')
    call('pico_midi_peaks');require();ld(BUF+7);case(2,'busy');ld(BUF+4);case(3,'busy');case(1,'busy')
    if vga:
        I(0xa9,86);I(0xa2,250);call('vga');I(0xc9,1);ne('upgrade')
        ld(0x7104);I(0xc9,250);ne('upgrade')
        put('vga_open',1)
    call('pico_profile_current');call('device')
    put('op',1);I(0xa9,0);call('catalog');I(0xc9,1);ne('upgrade')
    ld(BUF+4);ne('fault');ld(BUF+7);I(0x29,4);ne('folders');go('tracks')
    # Directory snapshot is fetched once. Repainting a page never calls SIO.
    L('folders');put('view',1);txt(3,21,'FOLDERS');txt(16,2,ui.options('P OPEN'));txt(17,2,ui.options('F TRACKS '));cmd(3);go('read')
    L('tracks');put('view',0);txt(3,21,'TRACKS ');txt(16,2,ui.options('P PLAY'));txt(17,2,ui.options('F FOLDERS'));cmd(2)
    L('read');ld(BUF+5);st('count');ld(BUF+7);I(0x29,2);st('child')
    txt(1,2,'/MIDI'.ljust(37));ld('child');eq('root');txt(1,7,'/')
    I(0xa2,30);L('path');A(0xbd,BUF+8);call('glyph');A(0x9d,at(1,8));E(0xca);a.r(0x10,'path')
    L('root');ld(BUF+7);I(0x29,1);eq('none');txt(3,38,'+');go('total')
    L('none');txt(3,38,' ')
    L('total');ld('count');call('number');st(at(3,37));A(0x8e,at(3,36));txt(3,35,'/')
    put('idx',0);put('pos',0);put('errors',0)
    L('fetch');ld('idx');A(0xcd,'count');eq('loaded');E(0x18);I(0x69,1);call('catalog');checkdir()
    A(0xae,'idx');E(0x8a);A(0x9d,'order');call('point')
    I(0xa2,31);L('chars');A(0xbd,BUF+8);call('glyph');L('writer');A(0x9d,CACHE);E(0xca);a.r(0x10,'chars')
    inc('idx');go('fetch')
    L('loaded');call('resetbar');ld('count');eq('empty')
    ld('view');ne('pick');ld('random');eq('ready');call('mix')
    L('ready');status('READY');go('draw')
    L('pick');status('CHOOSE FOLDER');go('draw')
    L('empty');status('NO MIDI FILES');ld('view');eq('draw');status('NO FOLDERS')
    L('draw');A(0xae,'pos');A(0xbd,'order');st('selected')
    txt(11,2,' '*36);txt(3,33,'--');ld('count');eq('blank')
    ld('selected');E(0x18);I(0x69,1);call('number');st(at(3,34));A(0x8e,at(3,33))
    A(0xae,'selected');call('point');I(0xa2,31);L('full');L('reader');A(0xbd,CACHE);A(0x9d,at(11,3));E(0xca);a.r(0x10,'full')
    L('blank');A(0xae,'selected');A(0xbd,'page');st('idx')
    for row in range(6):
        tag='row'+str(row);addr=at(4+row,21)
        A(0xae,'idx');A(0xec,'count');br(0xb0,tag+'empty')
        call('point');I(0xa9,0);A(0xec,'selected');E(0xd0,2);I(0xa9,128);st('inverse')
        I(0xa0,17);L(tag);L(tag+'read');A(0xb9,CACHE);A(0x0d,'inverse');A(0x99,addr);E(0x88);a.r(0x10,tag);go(tag+'end')
        L(tag+'empty');txt(4+row,21,' '*18);L(tag+'end');inc('idx')
    if vga:
        ld('selected');I(0xa2,252);call('vga');require()
    go('main')
    L('point')
    for b,label in enumerate(['low','high']):
        A(0xbd,label)
        for t in ['writer','reader']+['row'+str(k)+'read' for k in range(6)]:A(0x8d,t,b+1)
    ret()
    L('main')
    if vga:
        call('options')
        ld('state_v');A(0xcd,'previous_v');a.r(0xf0,'clean_v')
        st('previous_v');I(0xa2,254);call('vga');require()
        L('clean_v')
    call('frame');put(0x4d,0);ld(CH);E(0xaa);put(CH,255);E(0x8a)
    for k,t in [(28,'exit'),(33,'stop'),*ui.vertical_keys('prev','next'),(10,'play'),(12,'play'),(0,'loopkey'),(40,'randkey'),(62,'skipkey'),(56,'browse'),(11,'up'),(58,'drums')]:case(k,t)
    for k,n in zip([31,30,26,24,29],[1,2,3,4,8]):case(k,'dev'+str(n))
    L('poll');ld('phase');eq('main');case(4,'wait')
    call('pico_midi_peaks');require();ld('phase');case(1,'choose');case(2,'launch')
    ld(BUF+4);case(6,'bad');case(4,'done');call('analyse' if vga else 'meter');ld(RTC);E(0x38);A(0xed,'last');I(0xc9,12);br(0x90,'main')
    ld(RTC);st('last');call('time');go('main')
    L('browse');ld('phase');ne('poll');ld('child');ne('parent');ld('view');ne('tracks');go('folders')
    L('up');ld('phase');ne('poll');ld('child');eq('main')
    L('parent');cmd(5);go('folders')
    L('prev');ld('count');eq('main');ld('pos');ne('back');ld('count');st('pos')
    L('back');A(0xce,'pos');go('change')
    L('next');ld('count');eq('main');inc('pos');ld('pos');A(0xcd,'count');ne('change');put('pos',0)
    L('change');put('errors',0);ld('phase');ne('request');call('resetbar');go('draw')
    L('play');ld('count');eq('main');ld('phase');ne('poll');ld('view');eq('begin')
    put('op',4);ld('selected');E(0x18);I(0x69,1);call('catalog');checkdir();go('tracks')
    L('begin');put('errors',0)
    L('request');call('pico_midi_stop');require();call('clear');call('resetbar');put('phase',1);status('LOADING');go('draw')
    L('choose');ld(BUF+7);case(2,'main');ld(BUF+4);case(1,'main');case(3,'main')
    ld('selected');E(0x18);I(0x69,1);call('select');require();put('phase',2);go('main')
    L('launch');ld(BUF+4);case(6,'bad');I(0xc9,2);ne('main');ld(BUF+7);case(1,'send');case(3,'send');status('WAITING FOR USB');go('main')
    L('send');ld('mute');ne('muted');call('pico_midi_play');go('sent')
    L('muted');call('pico_midi_play_no_drums')
    L('sent');require();ld(BUF+4);case(3,'live');case(4,'live');go('bad')
    L('live');put('errors',0);put('phase',3);status('PLAYING')
    if vga:call('visual')
    call('time');go('main')
    L('done');ld(BUF+7);I(0xc9,3);ne('main');call('clear');put('fill',20);call('bar');status('FINISHED')
    L('advance');inc('pos');ld('pos');A(0xcd,'count');br(0x90,'request');ld('loop');ne('wrap')
    A(0xce,'pos');put('phase',0);go('main')
    L('wrap');put('pos',0);go('request')
    L('bad');call('clear');put('phase',0);ld(BUF+5);case(4,'usb');case(1,'file');case(2,'size')
    status('MIDI FORMAT ERR');go('maybe')
    L('file');status('FILE ERROR');go('maybe')
    L('size');status('SIZE ERROR')
    L('maybe');ld('skip');eq('main');inc('errors');ld('errors');A(0xcd,'count');br(0xb0,'main')
    put('phase',4);txt(12,19,'5S');ld(0x62);eq('ntsc');I(0xa9,250);go('deadline')
    L('ntsc');I(0xa9,44)
    L('deadline');E(0x18);A(0x6d,RTC);st('lo');ld(0x62);E(0x49,1);I(0x29,1);A(0x6d,RTC-1);st('hi');go('main')
    L('wait');ld(RTC);E(0x38);A(0xed,'lo');ld(RTC-1);A(0xed,'hi');br(0x30,'main');txt(12,19,'  ');go('advance')
    L('usb');status('USB ERROR');go('main')
    L('stop');ld('phase');eq('main');call('pico_midi_stop');require();put('phase',0);status('STOPPED');call('clear');call('resetbar');go('main')
    # The play order is a permutation. Toggle random without losing the current item.
    L('randkey');ld('view');ne('poll');ld('count');eq('poll');toggle('random');eq('sorted')
    txt(14,9,'ON ');call('mix');go('poll')
    L('sorted');txt(14,9,'OFF');ld('selected');st('pos');I(0xa2,63);L('linear');E(0x8a);A(0x9d,'order');E(0xca);a.r(0x10,'linear');go('poll')
    L('mix');A(0xae,'pos');ld('order');E(0x48);A(0xbd,'order');st('order');E(0x68);A(0x9d,'order');put('pos',0)
    A(0xae,'count');E(0xca);L('shuffle');I(0xe0,2);br(0x90,'mixed')
    ld(0xd20a);I(0x29,63);A(0x8e,'limit')
    L('mod');A(0xcd,'limit');a.r(0x90,'swap');A(0xed,'limit');go('mod')
    L('swap');E(0xa8,0xc8);A(0xbd,'order');E(0x48);A(0xb9,'order');A(0x9d,'order');E(0x68);A(0x99,'order');E(0xca);go('shuffle')
    L('mixed');ret()
    L('loopkey');toggle('loop');eq('nol');txt(14,21,'ON ');go('poll')
    L('nol');txt(14,21,'OFF');go('poll')
    L('skipkey');toggle('skip');eq('nos');txt(14,33,'ON ');go('poll')
    L('nos');txt(14,33,'OFF');ld('phase');case(4,'stop');go('poll')
    L('drums');ld('phase');ne('poll');toggle('mute');eq('drums_on');txt(2,36,'OFF');go('poll')
    L('drums_on');txt(2,36,'ON ');go('poll')
    models=load()
    for name in ['GAIA','SC55','FB01','EMT10','GM']:
        ident=models[name]['id'];L('dev'+str(ident));ld('phase');ne('poll')
        I(0xa2,ident);call('pico_profile_select');call('device');go('main')
    L('device');I(0xc9,1);ne('unknown');ld(BUF+11)
    for name in ['GAIA','SC55','FB01','EMT10','GM']:
        d=models[name];case(d['id'],'desc'+name)
    L('unknown');txt(2,9,'SELECT 1-5      ');ret()
    for name in ['GAIA','SC55','FB01','EMT10','GM']:
        L('desc'+name);I(0xa2,57);L('cmp'+name);A(0xbd,BUF+10);A(0xdd,'def'+name);ne('mismatch');E(0xca);a.r(0x10,'cmp'+name)
        txt(2,9,models[name]['label'][:16].ljust(16))
        if vga:I(0xa9,models[name]['id']);I(0xa2,255);call('vga')
        ret()
        L('def'+name);E(*record(models[name]))
    L('mismatch');txt(2,9,'PROFILE MISMATCH');ret()
    L('resetbar');txt(12,19,'  ');txt(12,24,'--:-- / --:--');put('fill',0);go('bar')
    L('time');call('meta');I(0xc9,1);ne('no_time');ld(BUF+14);I(0xc9,21);br(0xb0,'no_time');st('fill')
    for n in range(10):
        ld(BUF+4+n);E(0x38);I(0xe9,32);st(at(12,24+n+3*(n//5)))
    L('bar');txt(13,2,bytes([68]));txt(13,31,bytes([69]))
    A(0xae,'fill')
    for col in range(28):
        A(0xbd,'pixels',21*col);st(at(13,3+col))
    A(0xae,'fill')
    for k in range(4):A(0xbd,'pct'+str(k));st(at(13,33+k))
    L('no_time');ret()
    for k in range(4):
        L('pct'+str(k));E(*ui.codes(''.join(f'{i*5:03}%'[k] for i in range(21))))
    # Four double-width sprites cover groups of four voices. Synthesise
    # each two-pixel bar from the velocity peak and decay by one segment.
    L('meter')
    for k in range(16):
        ld(BUF+9+k*3);E(0xaa);A(0xbd,'scale');A(0xcd,'level',k);a.r(0xb0,'save'+str(k))
        A(0xad,'level',k);E(0x38);I(0xe9,1);L('save'+str(k));A(0x8d,'level',k)
    for sprite in range(4):
        I(0xa2,1);L('slice'+str(sprite));I(0xa9,0)
        for c in range(4):
            A(0xec,'level',sprite*4+c);E(0x90,2,0xd0,2);I(9,0x80>>(2*c))
        A(0xbc,'height');base=PM+1024+sprite*256
        for i in range(3):A(0x99,base+i)
        E(0xe8);I(0xe0,13);a.r(0xd0,'slice'+str(sprite))
    ret()
    L('clear')
    if vga:
        for reg,value in [*panel.PALETTE,(0x230,0),(0x231,DL>>8)]:put(reg,value)
        I(0xa2,0);I(0xa9,0);L('blank_v')
        for off in (0,256,512,544):A(0x9d,vg.BARS+off)
        E(0xe8);a.r(0xd0,'blank_v')
    I(0xa2,0);I(0xa9,0);L('wipe')
    for i in range(4):A(0x9d,PM+1024+i*256)
    E(0xe8);a.r(0xd0,'wipe');I(0xa2,15);L('zero');A(0x9d,'level');E(0xca);a.r(0x10,'zero');ret()
    L('glyph');I(0xc9,97);a.r(0x90,'print');I(0xc9,123);a.r(0xb0,'print');I(0x29,223)
    L('print');I(0xc9,32);a.r(0x90,'space');I(0xc9,96);a.r(0x90,'ascii');I(0xa9,63)
    L('ascii');E(0x38);I(0xe9,32);ret()
    L('space');I(0xa9,0);ret()
    L('number');I(0xa2,16);L('tens');I(0xc9,10);a.r(0x90,'ones');I(0xe9,10);E(0xe8);go('tens')
    L('ones');E(0x18);I(0x69,16);ret()
    L('busy');status('PLAYER BUSY');go('hold')
    L('upgrade');status('NEED VGA 0.7.24' if vga else 'NEED FW 0.7.18');go('hold')
    L('fault');status('SIO / SD ERROR');call('pico_midi_stop')
    L('hold')
    if vga:call('clear')
    txt(16,2,'ESC RETURN TO DOS'.ljust(37));L('holdkey');ld(CH);I(0xc9,28);ne('holdkey');go('restore')
    L('exit');ld('phase');eq('restore');call('pico_midi_stop');require()
    L('restore')
    if vga:
        ld('vga_open');eq('closed_v');I(0xa9,0);I(0xa2,251);call('vga')
        L('closed_v')
    put(0x22f,0);call('frame');put(0xd01d,0)
    for i in range(4):put(0xd000+i,0);put(0xd008+i,0);put(0xd00d+i,0)
    for i,v in reversed(list(enumerate(regs))):A(0xad,'saved',i);st(v)
    put(CH,255);call('frame');ret()
    p.frame(RTC)
    bus.emit(a,'catalog','directory',BUF,high='op')
    bus.emit(a,'select','select',BUF,high=1)
    bus.emit(a,'meta','metadata',BUF,low=1)
    bus.bind(a,BUF,80,'profile_current','profile_select','midi_peaks','midi_stop','midi_play','midi_play_no_drums')
    L('pixels')
    for col in range(28):E(*(70+max(0,min(8,i*224//20-col*8)) for i in range(21)))
    L('scale');E(*(min(12,(n*12+126)//127) for n in range(256)))
    L('height');E(*(121-4*n for n in range(13)))
    L('page');E(*(i//6*6 for i in range(64)))
    L('low');E(*((i*32)&255 for i in range(64)))
    L('high');E(*((CACHE+i*32)>>8 for i in range(64)))
    L('saved');E(*bytes(len(regs)));L('level');E(*bytes(16));L('order');E(*range(64))
    for v in 'view child count pos idx selected inverse errors phase mute fill last lo hi op loop random skip limit'.split():
        L(v);E(int(v=='skip'))
    if vga:
        L('state_v');E(0)
        L('previous_v');E(255)
        vg.emit(a)
    code=p.finish()
    assert a.base+len(code)<BUF
    return b'\xff\xff'+seg(a.base,code)+seg(PM,bytes(2048))+seg(SCREEN,screen)+bordered_display(p)+(vg.display(SCREEN)+vg.glyphs() if vga else b"")+seg(0x2e0,b'\x00\x40'),a.labels
if __name__=='__main__':
    data,_=build(vga='--vga' in sys.argv);Path(sys.argv[1]).parent.mkdir(parents=True,exist_ok=True);Path(sys.argv[1]).write_bytes(data);print('VGAPLAY 1.0' if '--vga' in sys.argv else 'JUKEBOX 2.3',len(data))
