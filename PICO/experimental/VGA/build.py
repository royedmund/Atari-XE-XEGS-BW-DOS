"""VGAMUSIC. 6502 keyboard, playlist control and full-screen ANTIC meters."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
import pico_bus as bus, pico_ui as ui
from asm6502 import ASM,seg
from vgaplay import STATES
from midi_profiles import load,record
BUF,DL,BARS,FONT,CH,RTC=0x7000,0x7300,0x7400,0x8800,0x2fc,20
COLS=[5*(c//2)+2*(c%2) for c in range(16)]

def display():
    dl=bytearray([0x70]*3)
    labels=bytearray(40)
    for row in range(24):
        addr=BARS+40*row
        dl.extend([0x44 if row<23 else 0x42,addr&255,addr>>8])
    dl.extend([0x41,DL&255,DL>>8])
    font=bytearray(1024)
    digits=['75557','26227','71747','71717','55711','74717','74757','71111','75757','75717']
    # Pack the complete label row into 40 custom text cells so that each
    # two-digit channel number is centred in a 20-dot slot.
    for x in range(40):labels[x]=40+x
    for c in range(16):
        for j,n in enumerate(f'{c+1:02}'):
            for y,v in enumerate(digits[int(n)]):
                for k in range(3):
                    if int(v)&(4>>k):
                        x=20*c+3+8*j+2*k
                        for dot in (x,x+1):
                            font[8*(40+dot//8)+y+2]|=128>>(dot%8)
    # Pair of 7-pixel bars in 20 colour pixels. The first occupies
    # pixels 1..7 and the second 11..17. Inverse 11 selects PF3.
    for i,bits in enumerate((0x55,0xaa,0xff,0x15,0x2a,0x3f,0x01,0x02,0x03,0x50,0xa0,0xf0),20):
        font[8*i:8*i+8]=bytes([0]+[bits]*6+[0])
    return seg(DL,dl)+seg(BARS,bytes(920)+labels)+seg(FONT,font)

def build(multi=False,tree_random=False,gaia=False,saa=False):
    if saa:
        if multi or gaia:raise ValueError('VGASAA is a single-output player')
        from saa_bank import check_bank
        check_bank()
        tree_random=True
    if gaia:multi=tree_random=True
    playlist=(multi or saa) and tree_random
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
    def ret():E(0x60)
    def status(name):
        if name in STATES:put('state_v',STATES.index(name))
    def checkdir():require();ld(BUF+4);ne('fault')
    def cmd(op,n=0):
        put('op',op);I(0xa9,n);call('catalog');checkdir()
    def toggle(v):ld(v);I(0x49,1);st(v)

    regs=[0x22f,0x230,0x231,0x2f3,0x2f4,*range(0x2c4,0x2c9)]
    L('start');E(0xd8)
    for i,v in enumerate(regs):ld(v);A(0x8d,'saved',i)
    if gaia:
        # CIO writes ATASCII to the DOS screen. Wait for a fresh RETURN
        # before requesting the setup sequence. ESC leaves MIDI untouched.
        msg=bytes([155]).join(line.encode() for line in (
            "", "VGAGAIA / PICO VGA8 0.7.42", "EMT-10 CH1 OMNI OFF / PROGRAM ON",
            "RD-6 CH16 / SC-55 ID17 RX SYSEX ON", "GAIA SYNTH CH1 / REMOTE OFF",
            "BLOCK CH1+16 ON GAIA FEED ONLY", "RETURN SEND SETUP / ESC CANCEL",""))
        assert len(msg)<256
        I(0xa2,0);put(0x342,11)
        for high in range(2):
            a.lo(0xa9,'confirm_msg',bool(high));st(0x344+high)
        put(0x348,len(msg));put(0x349,0);call(0xe456)
        put(CH,255);L('confirm');ld(CH);case(12,'confirmed');I(0xc9,28);ne('confirm')
        put(CH,255);ret()
        L('confirm_msg');E(*msg)
        L('confirmed');put(CH,255)
    call('levels');I(0xc9,1);ne('upgrade')
    ld(BUF+7);case(2,'busy');ld(BUF+4);case(3,'busy');case(1,'busy')
    I(0xa9,(bus.CALLS['vga_saa'][1] if saa else bus.CALLS['vga_gaia'][1] if gaia else 91 if multi else 88) if tree_random else (87 if multi else 86));I(0xa2,250);call('vga');I(0xc9,1);ne('upgrade')
    if gaia or saa:
        for offset,value in enumerate(b'META'+bytes([250,94 if saa else 93])):
            ld(0x7100+offset);I(0xc9,value);ne('upgrade')
    put(0x22f,0);call('frame')
    for v,n in [(0x230,0),(0x231,DL>>8),(0x2f3,2),(0x2f4,FONT>>8),
                (0x2c4,0xca),(0x2c5,0x1e),(0x2c6,0),(0x2c7,0x38),(0x2c8,0),(CH,255)]:
        put(v,n)
    put(0x22f,34);call('frame')
    if multi:
        I(0xa9,2);I(0xa2,255);call('vga');require()
    elif not saa:call('pico_profile_current');call('device')
    if playlist:L('root_list');put('queued',0);put('phase',0)
    put('op',1);I(0xa9,0);call('catalog');require()
    ld(BUF+4);ne('fault');ld(BUF+7);I(0x29,4);ne('folders');go('tracks')

    L('folders');put('view',1);cmd(3);go('read')
    L('tracks');put('view',0);cmd(2)
    L('read');ld(BUF+5);st('count');ld(BUF+7);I(0x29,2);st('child')
    put('idx',0);put('pos',0)
    if tree_random:ld('phase');case(5,'fetch')
    put('errors',0)
    L('fetch');ld('idx');A(0xcd,'count');eq('loaded');E(0x18);I(0x69,1);call('catalog');checkdir()
    A(0xae,'idx');E(0x8a);A(0x9d,'order');inc('idx');go('fetch')
    L('loaded')
    if tree_random:
        ld('phase');case(5,'random_ready')
    ld('count');eq('empty')
    ld('view');ne('pick')
    if not tree_random:ld('random');eq('ready');call('mix')
    L('ready');status('READY');go('draw')
    L('pick');status('CHOOSE FOLDER');go('draw')
    L('empty');status('NO MIDI FILES');ld('view');eq('draw');status('NO FOLDERS')
    L('draw');A(0xae,'pos');A(0xbd,'order');st('selected')

    ld('selected');I(0xa2,252);call('vga');require();go('main')
    L('main')
    call('options')
    ld('state_v');A(0xcd,'previous_v');a.r(0xf0,'clean_v')
    st('previous_v');I(0xa2,254);call('vga');require()
    L('clean_v')
    call('frame');put(0x4d,0);ld(CH);E(0xaa);put(CH,255);E(0x8a)
    for k,t in [(28,'exit'),(33,'stop'),*ui.vertical_keys('prev','next'),(10,'play'),(12,'play'),(0,'loopkey'),(40,'randkey'),(62,'skipkey'),(56,'browse'),(11,'up'),*([(58,'drums')] if not saa else [])]:case(k,t)
    if multi:
        for k,t in [(31,'piano'),(30,'all12'),(18,'route_next'),(21,'route_prev'),
                    (42,'route_cycle'),(45,'route_reset')]:case(k,t)
    elif saa:
        for key in ui.NAV_LEFT:case(key,'slot_back')
        for key in ui.NAV_RIGHT:case(key,'slot_next')
        for key,target in [(21,'source_back'),(18,'source_next'),(50,'mix')]:case(key,target)
    else:
        for k,n in zip([31,30,26,24,29],[1,2,3,4,8]):case(k,'dev'+str(n))
    L('poll');ld('phase');eq('main');case(4,'wait')
    if tree_random:case(5,'random_poll');case(6,'choose_track')
    call('levels');require();ld('phase');case(1,'choose');case(2,'launch')

    ld(BUF+4);case(6,'bad');case(4,'done');I(0xc9,3);ne('stop')
    call('paint');go('main')
    L('browse');ld('phase');ne('poll')
    if playlist:ld('queued');ne('leave_list')
    ld('child');ne('parent');ld('view');ne('tracks');go('folders')
    L('up');ld('phase');ne('poll')
    if playlist:ld('queued');ne('leave_list')
    ld('child');eq('main')
    L('parent');cmd(5);go('folders')
    L('prev')
    if tree_random:ld('phase');case(5,'poll');case(6,'poll')
    ld('count');eq('main');ld('pos');ne('back');ld('count');st('pos')
    L('back');A(0xce,'pos');go('change')
    L('next')
    if tree_random:ld('phase');case(5,'poll');case(6,'poll')
    ld('count');eq('main');inc('pos');ld('pos');A(0xcd,'count');ne('change');put('pos',0)
    L('change');put('errors',0);ld('phase');ne('request');go('draw')
    L('play')
    if tree_random:ld('phase');ne('poll');ld('random');ne('begin')
    ld('count');eq('main');ld('phase');ne('poll');ld('view');eq('begin')
    put('op',4);ld('selected');E(0x18);I(0x69,1);call('catalog');checkdir();go('tracks')
    L('begin');put('errors',0)
    L('request');call('pico_midi_stop');require();call('clear');put('phase',1);status('LOADING');go('draw')
    L('choose');ld(BUF+7);case(2,'main');ld(BUF+4);case(1,'main');case(3,'main')
    if tree_random:
        if playlist:
            ld('queued');eq('no_list');ld('random');eq('root_list');go('choose_track')
            L('no_list')
        ld('random');ne('random_start')
        L('choose_track')
    ld('selected');E(0x18);I(0x69,1);call('select');require();put('phase',2);go('main')
    if tree_random:
        # D/6 start and short polling batches. Key loop remains responsive.
        L('random_start');put('phase',5);put('state_v',14);put('op',6);I(0xa9,3 if playlist else 0);call('catalog');require();go('random_reply')
        L('random_poll');put('op',6);I(0xa9,1);call('catalog');require()
        L('random_reply');ld(BUF+4);case(6,'main');case(7,'random_empty');I(0xc9,0);ne('random_error')
        ld(BUF+6);eq('random_error');E(0x38);I(0xe9,1);A(0xcd,BUF+5);br(0xb0,'random_error');st('random_pos')
        go('tracks')
        L('random_ready')
        if playlist:put('queued',1)
        ld('random_pos');st('pos');put('phase',6);status('LOADING');go('draw')
        L('random_empty');put('phase',0);status('NO MIDI FILES');go('main')
        L('random_error');put('phase',0)
        if not playlist:put('count',0)
        status('FILE ERROR');go('main')
    L('launch');ld(BUF+4);case(6,'bad');I(0xc9,2);ne('main');ld(BUF+7);case(1,'send');case(3,'send');status('WAITING FOR USB');go('main')
    if multi:
        L('send');ld('route_mode');A(0x0d,'mute');I(0x09,84);call('routed')
    elif saa:
        L('send');call('pico_saa_play')
    else:
        L('send');ld('mute');ne('muted');call('pico_midi_play');go('sent')
        L('muted');call('pico_midi_play_no_drums')
    L('sent');require();ld(BUF+4);case(3,'live');case(4,'live');go('bad')
    L('live');put('errors',0);put('phase',3);status('PLAYING')

    go('main')
    L('done');call('clear');ld(BUF+7);I(0xc9,3);ne('main');status('FINISHED')
    L('advance')
    if playlist:
        ld('random');eq('sequential')
        ld('queued');eq('request')
        inc('pos');ld('pos');A(0xcd,'count');br(0x90,'request')
        # Keep the final row valid while looking for the next batch.
        A(0xce,'pos');ld('loop');ne('wrap')
        put('phase',1);call('pico_midi_stop');require();go('random_start')
        L('sequential')
    elif tree_random:ld('random');ne('request')
    inc('pos');ld('pos');A(0xcd,'count');br(0x90,'request');ld('loop');ne('wrap')
    A(0xce,'pos');put('phase',0);go('main')
    L('wrap');put('pos',0);go('request')
    L('bad');call('clear');put('phase',0);ld(BUF+5);case(4,'usb');case(1,'file');case(2,'size')
    status('MIDI FORMAT ERR');go('maybe')
    L('file');status('FILE ERROR');go('maybe')
    L('size');status('SIZE ERROR')
    L('maybe');ld('skip');eq('main');inc('errors')
    if tree_random:
        ld('random');eq('local_limit');ld('errors');I(0xc9,8);br(0xb0,'main');go('delay')
        L('local_limit')
    ld('errors');A(0xcd,'count');br(0xb0,'main')
    if tree_random:L('delay')
    put('phase',4);ld(0x62);eq('ntsc');I(0xa9,250);go('deadline')
    L('ntsc');I(0xa9,44)
    L('deadline');E(0x18);A(0x6d,RTC);st('lo');ld(0x62);E(0x49,1);I(0x29,1);A(0x6d,RTC-1);st('hi');go('main')
    L('wait');ld(RTC);E(0x38);A(0xed,'lo');ld(RTC-1);A(0xed,'hi');br(0x30,'main');go('advance')
    L('usb');status('USB ERROR');go('main')
    L('stop');ld('phase');eq('main');call('pico_midi_stop');require();put('phase',0);status('STOPPED');call('clear');go('main')
    if tree_random:
        L('randkey');ld('phase');case(5,'poll');case(6,'poll')
        if playlist:
            ld('queued');eq('toggle_random')
            L('leave_list');put('random',0);go('request')
            L('toggle_random')
        toggle('random');go('poll')
    else:
        # The play order is a permutation. Toggle random without losing the current item.
        L('randkey');ld('view');ne('poll');ld('count');eq('poll');toggle('random');eq('sorted')
        call('mix');go('poll')
        L('sorted');ld('selected');st('pos');I(0xa2,63);L('linear');E(0x8a);A(0x9d,'order');E(0xca);a.r(0x10,'linear');go('poll')
        L('mix');A(0xae,'pos');ld('order');E(0x48);A(0xbd,'order');st('order');E(0x68);A(0x9d,'order');put('pos',0)
        A(0xae,'count');E(0xca);L('shuffle');I(0xe0,2);br(0x90,'mixed')
        ld(0xd20a);I(0x29,63);A(0x8e,'limit')
        L('mod');A(0xcd,'limit');a.r(0x90,'swap');A(0xed,'limit');go('mod')
        L('swap');E(0xa8,0xc8);A(0xbd,'order');E(0x48);A(0xb9,'order');A(0x9d,'order');E(0x68);A(0x99,'order');E(0xca);go('shuffle')
        L('mixed');ret()
    L('loopkey');toggle('loop');go('poll')
    L('skipkey');toggle('skip');eq('nos');go('poll')
    L('nos');ld('phase');case(4,'stop');go('poll')
    L('drums');ld('phase');ne('poll');toggle('mute');go('poll')
    if multi:
        L('piano');ld('phase');ne('poll');put('route_mode',0);I(0xa9,1);go('mode')
        L('all12');ld('phase');ne('poll');put('route_mode',2);I(0xa9,2)
        L('mode');I(0xa2,255);call('vga');require();go('main')
        L('route_next');ld('phase');ne('poll');inc('route_cursor');ld('route_cursor');I(0x29,15);st('route_cursor');go('route_select')
        L('route_prev');ld('phase');ne('poll');A(0xce,'route_cursor');ld('route_cursor');I(0x29,15);st('route_cursor')
        L('route_select');ld('route_cursor');I(0xa2,249);call('vga');go('main')
        L('route_cycle');ld('phase');ne('poll');ld('route_cursor');case(9,'main')
        ld('route_cursor');I(0x09,16);go('route_send')
        L('route_reset');ld('phase');ne('poll');I(0xa9,32)
        L('route_send');I(0xa2,249);call('vga');go('main')
    elif saa:
        # The low nibble holds a zero-based DOS slot. The high nibble is
        # the melodic source index, with zero for MIX. Only change at rest.
        for label,step in [('source_back',240),('source_next',16)]:
            L(label);ld('phase');ne('poll');ld('source');E(0x18);I(0x69,step);go('set_source')
        L('mix');ld('phase');ne('poll');I(0xa9,0)
        L('set_source');st('source');go('configure')
        L('slot_back');ld('phase');ne('poll');ld('slot');ne('decrement');put('slot',12)
        L('decrement');A(0xce,'slot');go('configure')
        L('slot_next');ld('phase');ne('poll');inc('slot');ld('slot');I(0xc9,12);ne('configure');put('slot',0)
        L('configure');ld('source');A(0x0d,'slot');I(0xa2,248);call('vga');require();go('main')
        L('source');E(0);L('slot');E(0)
    else:
        models=load()
        for name in ['GAIA','SC55','FB01','EMT10','GM']:
            ident=models[name]['id'];L('dev'+str(ident));ld('phase');ne('poll')
            I(0xa2,ident);call('pico_profile_select');call('device');go('main')
        L('device');I(0xc9,1);ne('unknown');ld(BUF+11)
        for name in ['GAIA','SC55','FB01','EMT10','GM']:
            d=models[name];case(d['id'],'desc'+name)
        L('unknown');ret()
        for name in ['GAIA','SC55','FB01','EMT10','GM']:
            L('desc'+name);I(0xa2,57);L('cmp'+name);A(0xbd,BUF+10);A(0xdd,'def'+name);ne('mismatch');E(0xca);a.r(0x10,'cmp'+name)
            I(0xa9,models[name]['id']);I(0xa2,255);call('vga')
            ret()
            L('def'+name);E(*record(models[name]))
        L('mismatch');ret()

    L('clear');I(0xa2,0);I(0xa9,0);L('blank')
    for off in (0,256,512,664):A(0x9d,BARS+off)
    E(0xe8);a.r(0xd0,'blank');ret()
    # Levels arrive as ready-to-draw segment counts. No MIDI decoding,
    # scaling or decay on the 6502.
    L('paint')
    for parity in (0,1):
        name='odd' if parity else 'even'
        I(0xa2,14+parity);L(name)
        A(0x8e,'index');A(0xbc,BUF+8);A(0xbd,'left');E(0xaa)
        for row in range(23):
            tag=name+str(row)
            I(0xc0,23-row);a.r(0x90,'off'+tag)
            code=150 if row<4 else 21 if row<12 else 20
            parts=(6,0,9) if parity else (3,0)
            for i,delta in enumerate(parts):
                I(0xa9,code+delta);A(0x9d,BARS+40*row+i)
            go('next'+tag)
            L('off'+tag);I(0xa9,0)
            for i in range(len(parts)):A(0x9d,BARS+40*row+i)
            L('next'+tag)
        A(0xae,'index');E(0xca,0xca,0x30,3);go(name)
    ret()
    L('left');E(*COLS)
    # Before the meter screen is installed DOS still owns the display.
    for label,msg in [('busy','MIDI BUSY / STOP PLAYBACK'),('upgrade','NEED VGASAA VGA8 0.7.43 / CHECK USB' if saa else 'NEED VGA8 GAIA FW 0.7.42 / CHECK USB' if gaia else 'VGA START FAILED / RUN VGA8DIAG')]:
        L(label);I(0xa2,0);put(0x342,11)
        for high in range(2):
            a.lo(0xa9,label+'_msg',bool(high));st(0x344+high)
        put(0x348,len(msg)+2);put(0x349,0);call(0xe456);ret()
        L(label+'_msg');E(155,*msg.encode(),155)
    L('fault');call('clear');call('pico_midi_stop');I(0xa9,13);I(0xa2,254);call('vga');go('restore')
    L('exit');ld('phase');eq('restore');call('pico_midi_stop')
    L('restore');I(0xa9,0);I(0xa2,251);call('vga')
    put(0x22f,0);call('frame')
    for i,v in reversed(list(enumerate(regs))):A(0xad,'saved',i);st(v)
    put(CH,255);call('frame');ret()
    L('frame');ld(RTC);L('frame_wait');A(0xcd,RTC);a.r(0xf0,'frame_wait');ret()
    bus.emit(a,'levels','vu16',BUF,low=27)
    bus.emit(a,'catalog','directory',BUF,high='op')
    bus.emit(a,'select','select',BUF,high=1)
    if multi:
        bus.bind(a,BUF,80,'midi_stop')
        bus.emit(a,'routed','play',BUF,low=None)
    elif saa:bus.bind(a,BUF,80,'midi_stop','saa_play')
    else:bus.bind(a,BUF,80,'profile_current','profile_select','midi_stop','midi_play','midi_play_no_drums')
    L('saved');E(*bytes(len(regs)));L('order');E(*range(64))
    for v in 'view child count pos idx selected errors phase mute lo hi op loop random skip limit state_v index'.split():
        L(v);E(int(v=='skip'))
    if tree_random:L('random_pos');E(0)
    if playlist:L('queued');E(0)
    if multi:
        L('route_mode');E(2);L('route_cursor');E(0)
    L('previous_v');E(255)
    L('options')
    A(0xad,'mute')
    for name in ('skip','loop','random'):E(0x0a);A(0x0d,name)
    A(0xcd,'old_flags');a.r(0xf0,'same_flags')
    A(0x8d,'old_flags');I(0xa2,253);call('vga')
    L('same_flags');E(0x60)
    L('old_flags');E(255)
    bus.emit(a,'vga','metadata',0x7100,high=None)


    code=a.finish()
    assert a.base+len(code)<BUF
    return b'\xff\xff'+seg(a.base,code)+display()+seg(0x2e0,b'\x00\x40'),a.labels

if __name__=='__main__':
    multi='--multi' in sys.argv
    data,_=build(multi=multi,tree_random="--tree-random" in sys.argv,gaia="--gaia" in sys.argv,saa="--saa" in sys.argv)
    Path(sys.argv[1]).write_bytes(data)
    print('VGASAA' if '--saa' in sys.argv else 'VGAGAIA' if '--gaia' in sys.argv else 'VGAMULTI' if multi else 'VGAMUSIC',len(data))
