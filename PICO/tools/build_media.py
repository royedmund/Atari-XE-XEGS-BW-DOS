"""Original Atari media applications, using the common MUS1 and GFX1 SDK."""
from pathlib import Path
import argparse
import struct
from asm6502 import ASM,seg
import pico_protocol as api
import pico_ui as ui
from pico_media import Canvas,Event,clip_pages,note_events,score,rd6_voices,rd6_grid,BLUE,WHITE,BLACK,CYAN,GREEN
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'atari/media'
BASE,BUF,SCREEN,DL,CH=0x4000,0x7000,0x8000,0x8400,0x2fc
NAMES=('MIDISYN','MIDIDRUM','MIDISONG','MIDISFX')
RD6_VOICES=rd6_voices()
LANES=len(RD6_VOICES)
STEPS=16
GRID_SIZE=LANES*STEPS
GRID_ROW=11
PRESET_ROW=5
assert LANES==8 and GRID_SIZE==128
# Original patterns; lane order matches the shared RD-6 device profile.
DRUMS=(
 ('STRAIGHT 120',120,50,(
  'X---x---X---x---','----X-------X---','------------x---','--------------x-',
  '--------.-.-----','X---------------','-------x-------x','x-x-x-x-x-x-x-x-')),
 ('SHUFFLE 100',100,66,(
  'X-----x-X---x---','----X-------X---','----------x-----','--------------x-',
  '----------x---x-','X---------------','-------x-------x','x.x.x.x.x.x.x.x.')),
 ('ELECTRO 128',128,50,(
  'X--x--x-X--x----','----X-----.-X---','------x---------','--------------x-',
  '----x-----x-X---','X-------x-------','---x-------x----','x-x.x-x.x-x.x-x.')),
 ('HALF TIME 90',90,56,(
  'X-------x---x---','--------X-------','------x---------','--------------x-',
  '------.-------x-','X---------------','-------x-------x','x--.x--.x--.x--.')),
 ('VOICE CHECK 90',90,50,tuple('-'*(2*i)+'X'+'-'*(15-2*i) for i in range(LANES))),
)
def drum_clip(pattern):
    name,bpm,swing,lanes=pattern
    return name,*rd6_grid(lanes,bpm,swing)

def presets(name):
    if name=='MIDIDRUM':return [drum_clip(p) for p in DRUMS]
    if name=='MIDISYN':
        result=[]
        for label,patch,keys in [('ELECTRIC PIANO',4,(60,64,67)),('WARM PAD',89,(60,63,67)),
                                 ('SQUARE LEAD',80,(60,67,72)),('SYNTH BRASS',62,(60,64,69))]:
            e=[Event(0,0xc1,patch)]
            for k in keys:e+=note_events(20,1,k,650,83)
            for j,k in enumerate(keys+keys[::-1]):e+=note_events(800+j*170,1,k,130,100)
            result.append((label,e,1900,patch))
        return result
    if name=='MIDISONG':
        return [(label,*score(text,ch=1,program=patch,bpm=bpm),None) for label,text,patch,bpm in (
            ('MORNING WALK','C4:4 E4:8 G4:8 A4:4 G4:4 F4:8 E4:8 D4:4 C4:2',0,112),
            ('BLUE MOUNTAIN','A3:4 C4:4 E4:8 D4:8 C4:4 R:8 E4:8 G4:4 A4:2',48,84),
            ('NIGHT SIGNAL','D4:8 F4:8 A4:8 C5:8 A4:8 F4:8 E4:4 D4:2',81,126))]
    result=[]
    for label,patch,n,bends in [('LIFT OFF',81,48,[8192,10240,12288,14336,16383]),
                                ('FALLING SIGNAL',80,76,[8192,6144,4096,2048,0]),
                                ('PULSE BEACON',87,64,[8192,9000,8192,7384,8192]),
                                ('STAR CHIME',10,84,[8192,8192,9216,8192,8192])]:
        e=[Event(0,0xc1,patch),Event(0,0xb1,1,30),*note_events(15,1,n,800,90)]
        for i,v in enumerate(bends):e.append(Event(100+i*140,0xe1,v&127,v>>7))
        e.append(Event(830,0xe1,0,64));result.append((label,e,1100,None))
    return result

def build(name,labels=False):
    if name=='MIDISYN':
        from build_gaia_view import build as studio
        product=studio(dual=True)
        return product if labels else product[0]
    if name=='MIDIDRUM':
        from dual_drum import build as workstation
        return workstation(presets(name),RD6_VOICES,DRUMS,labels)
    return build_clip(name,labels)

def build_clip(name,labels=False):
    # Retain the original MUS1 demos for legacy regression tests.
    drum=name=='MIDIDRUM';synth=name=='MIDISYN'
    preset_row=PRESET_ROW if drum else 6
    bank=presets(name);bundles=[clip_pages(e,d) for _,e,d,_ in bank]
    a=ASM(BASE);E,L,I,A,R=a.e,a.label,a.i,a.a,a.r
    panel=ui.UI(a,SCREEN)
    def put(p,v):I(0xa9,v);A(0x8d,p)
    def js(s):A(0x20,s)
    def address_byte(label,high):
        a.fix.append((len(a.b),label,0,'h' if high else 'l'));E(0)
    def j(s):A(0x4c,s)
    def far(op,s):E(op^0x20,3);j(s)
    def cio(cmd):put(0x352,cmd);I(0xa2,16);js(0xe456)
    regs=(0x22f,0x230,0x231,0x2f3,0x2f4,0x2c5,0x2c6,0x2c8,0x26f,0x2be)
    L('main');E(0xd8)
    A(0xad,0x350);I(0xc9,255);R(0xf0,'open_key');E(0x60)
    L('open_key')
    for i in range(2):a.lo(0xa9,'keyboard',bool(i));A(0x8d,0x354+i)
    put(0x35a,4);put(0x35b,0);cio(3)
    A(0xad,0x353);I(0xc9,1);R(0xf0,'start');E(0x60)
    L('start')
    for i,p in enumerate(regs):A(0xad,p);A(0x8d,'saved',i)
    put(0x22f,0);js('frame')
    I(0xa2,0);I(0xa9,0);L('blank')
    for i in range(4):A(0x9d,SCREEN+256*i)
    E(0xe8);R(0xd0,'blank')
    for p,v in [(0x230,DL&255),(0x231,DL>>8),(0x2f3,2),(0x2f4,0xe0),
                *ui.PALETTE,(0x26f,0),(0x22f,0x22),(0x2be,0),(CH,255)]:put(p,v)
    panel.text(0,0,ui.title({'MIDISYN':'MIDI SYNTH','MIDIDRUM':'RD-6 DRUM GRID','MIDISONG':'MIDI SONGS','MIDISFX':'MIDI EFFECTS'}[name],'1.1'))
    panel.text(2,2,'BEHRINGER RD-6 / MIDI CH 10' if drum else 'USB MIDI / PICO TIMED CLIPS')
    panel.text(4,2,'SELECTED')
    for i,(label,_,_,_) in enumerate(bank):panel.text(preset_row+i,4,label.ljust(25))
    if drum:
        panel.text(GRID_ROW-1,8,'1234567890123456')
        for i,(label,_) in enumerate(RD6_VOICES):panel.text(GRID_ROW+i,1,label)
        panel.text(21,2,'W/S LANE  A/D STEP  SPACE HIT')
        panel.text(22,2,'- OFF  . SOFT  X NORMAL  * ACCENT')
    elif synth:panel.text(13,2,'1-8  AUDITION C4 THROUGH C5')
    elif name=='MIDISONG':panel.text(13,2,'ORIGINAL TEXT SCORES / CH 02')
    else:panel.text(13,2,'GM PATCH AND PITCH BEND / CH 02')
    panel.text(20,2,ui.options('P PLAY  L LOOP  X STOP  N NEXT'))
    panel.text(23 if drum else 22,2,ui.options('SELECT OR ESC EXIT'))
    for v in ('owner','video','selection','generation','state','usb','lane','step'):put(v,0)
    put('last_status',255)
    js('api_music_probe');far(0xf0,'unavailable')
    A(0xad,BUF+5);far(0xd0,'unavailable')
    put('owner',1);js('api_music_open');far(0xf0,'failure')
    A(0xad,BUF+5);I(0xc9,1);far(0xd0,'failure')
    # Optional VGA on the same GFX1 framebuffer. Never close someone else's display.
    js('api_vga_gfx_probe');R(0xf0,'novideo');A(0xad,BUF+5);R(0xd0,'novideo')
    js('api_vga_gfx_open');R(0xf0,'novideo');A(0xad,BUF+5);I(0xc9,1);R(0xd0,'novideo');put('video',1);A(0xad,0x13);A(0x8d,'heartbeat')
    L('novideo');js('select_preset')
    # Mirror static screen rows to VGA (80x30, 40 cells on the left, optional).
    for row in ((0,2,4,20,21,22,23) if drum else (0,2,4,6,7,8,9,11,12,13,14,15,17,18,20,22)):
        I(0xa9,row);js('mirror')
    L('poll')
    # Renew the independent 120-second VGA lease while idle or looping.
    A(0xad,'video');R(0xf0,'poll_music')
    A(0xad,0x13);E(0x38);A(0xed,'heartbeat');I(0xc9,8);R(0x90,'poll_music')
    A(0xad,0x13);A(0x8d,'heartbeat');js('api_vga_gfx_probe');R(0xf0,'lost')
    A(0xad,BUF+5);I(0xc9,1);R(0xf0,'poll_music')
    L('lost');put('video',0)
    L('poll_music');js('api_music_probe');far(0xf0,'failure')
    A(0xad,BUF+5);I(0xc9,1);far(0xd0,'failure')
    A(0xad,BUF+6);A(0x8d,'state');A(0xad,BUF+7);A(0x8d,'usb')
    js('status');A(0xad,0x14);A(0x8d,'tick')
    L('loop')
    A(0xad,0xd01f);I(0x29,2);far(0xf0,'exit')
    A(0xad,CH);I(0xc9,255);R(0xf0,'idle')
    put(0x358,0);put(0x359,0);cio(7);A(0x8d,'key')
    A(0xad,0x353);I(0xc9,1);far(0xd0,'exit')
    A(0xad,'key');I(0xc9,27);far(0xf0,'exit');I(0xc9,97);R(0x90,'key_ready');I(0xc9,123);R(0xb0,'key_ready');I(0x29,223)
    L('key_ready');A(0x8d,'key')
    for key,target in [('X','stop'),('P','once'),('L','repeat'),('N','next')]+(
            [('W','up'),('S','down'),('A','left'),('D','right'),(' ','edit')] if drum else []):
        I(0xc9,ord(key));far(0xf0,target)
    if synth:
        I(0xc9,ord('1'));R(0x90,'idle');I(0xc9,ord('8')+1);R(0xb0,'idle')
        E(0x38);I(0xe9,ord('1'));A(0x8d,'note_index');j('audition')
    L('idle');A(0xad,0x14);E(0x38);A(0xed,'tick');I(0xc9,8);far(0x90,'loop');j('poll')
    L('stop');js('api_music_stop');far(0xf0,'failure');j('poll')
    L('next');js('editable');far(0xf0,'poll');A(0xee,'selection');A(0xad,'selection')
    I(0xc9,len(bank));R(0x90,'next_ok');put('selection',0)
    L('next_ok');js('select_preset');j('poll')
    L('once');put('repeat_flag',0);j('play')
    L('repeat');put('repeat_flag',1)
    L('play');js('editable');far(0xf0,'poll');js('usb_ready');far(0xf0,'poll')
    A(0xae,'selection');A(0xbd,'cliplo');A(0x8d,'source',1);A(0xbd,'cliphi');A(0x8d,'source',2)
    A(0xbd,'pages');A(0x8d,'remaining');put('page',0);A(0xee,'generation')
    L('upload');I(0xa0,0)
    L('source');A(0xb9,0xffff);A(0x99,BUF);E(0xc8);I(0xc0,128);R(0xd0,'source')
    A(0xad,'repeat_flag');A(0x8d,BUF+1);A(0xad,'generation');A(0x8d,BUF+4)
    if drum:js('patch_grid')
    A(0xad,'page');js('api_music_load');far(0xf0,'failure')
    E(0x18);A(0xad,'source',1);I(0x69,128);A(0x8d,'source',1);A(0xad,'source',2);I(0x69,0);A(0x8d,'source',2)
    A(0xee,'page');A(0xce,'remaining');R(0xd0,'upload')
    L('play_uploaded');A(0xae,'generation');js('api_music_play');far(0xf0,'failure');j('poll')
    if synth:
        L('audition');js('editable');far(0xf0,'poll');js('usb_ready');far(0xf0,'poll')
        I(0xa2,127);L('audcopy');A(0xbd,'audpacket');A(0x9d,BUF);E(0xca);R(0x10,'audcopy')
        A(0xee,'generation');A(0xad,'generation');A(0x8d,BUF+4)
        A(0xae,'selection');A(0xbd,'programs');A(0x8d,BUF+11)
        A(0xae,'note_index');A(0xbd,'notes');A(0x8d,BUF+16);A(0x8d,BUF+21)
        I(0xa9,0);js('api_music_load');far(0xf0,'failure');j('play_uploaded')
    if drum:
        for label,var,delta,mask in [('up','lane',-1,LANES-1),('down','lane',1,LANES-1),('left','step',-1,15),('right','step',1,15)]:
            L(label);js('editable');far(0xf0,'poll');A(0xad,var);E(0x18);I(0x69,delta);I(0x29,mask);A(0x8d,var)
            js('grid_view');j('poll')
        L('edit');js('editable');far(0xf0,'poll')
        A(0xad,'step');E(0x0a,0x0a,0x0a);A(0x0d,'lane');E(0xaa)
        A(0xbd,'grid');I(0xc9,0);R(0xf0,'soft');I(0xc9,55);R(0xf0,'normal')
        I(0xc9,92);R(0xf0,'accent');I(0xa9,0);j('set_hit')
        L('soft');I(0xa9,55);j('set_hit');L('normal');I(0xa9,92);j('set_hit');L('accent');I(0xa9,120)
        L('set_hit');A(0x9d,'grid');js('grid_view');j('poll')
        L('patch_grid');A(0xae,'page');A(0xbd,'gridstart');E(0xaa)
        A(0xae,'page');A(0xbd,'gridend');A(0x8d,'limit')
        A(0xae,'page');A(0xbd,'gridstart');E(0xaa)
        L('patch_loop');A(0xbc,'gridoff');A(0xbd,'grid');A(0x99,BUF)
        R(0xf0,'patch_off');I(0xa9,0x99);R(0xd0,'patch_status')
        L('patch_off');I(0xa9,0x89)
        L('patch_status');E(0x88,0x88);A(0x99,BUF)
        E(0xe8);A(0xec,'limit');R(0xd0,'patch_loop');E(0x60)
        L('grid_view')
        # Update all 128 visible cells only when editing or selecting a pattern.
        for lane in range(LANES):
            I(0xa2,0);L(f'grid_{lane}')
            E(0x8a,0x0a,0x0a,0x0a,0xa8);A(0xb9,'grid',lane)
            I(0xc9,0);R(0xf0,f'empty_{lane}');I(0xc9,55);R(0xf0,f'soft_{lane}')
            I(0xc9,92);R(0xf0,f'normal_{lane}');I(0xa9,ord('*')-32);j(f'draw_{lane}')
            L(f'empty_{lane}');I(0xa9,ord('-')-32);j(f'draw_{lane}')
            L(f'soft_{lane}');I(0xa9,ord('.')-32);j(f'draw_{lane}')
            L(f'normal_{lane}');I(0xa9,ord('X')-32)
            L(f'draw_{lane}');E(0x48);A(0xad,'lane');I(0xc9,lane);R(0xd0,f'not_{lane}')
            A(0xec,'step');R(0xd0,f'not_{lane}');E(0x68);I(0x09,128);j(f'write_{lane}')
            L(f'not_{lane}');E(0x68)
            L(f'write_{lane}');A(0x9d,SCREEN+40*(GRID_ROW+lane)+8);E(0xe8);I(0xe0,16);R(0xd0,f'grid_{lane}')
        js('grid_vga');E(0x60)
        L('grid_vga');A(0xad,'video');R(0xd0,'grid_vga_on');E(0x60)
        L('grid_vga_on')
        def text_packet(label):
            I(0xa2,83);tag='copy_'+label;L(tag);A(0xbd,label);A(0x9d,BUF);E(0xca);R(0x10,tag)
            js('api_vga_text');far(0xf0,'grid_lost')
        text_packet('grid_header')
        for lane in range(LANES):
            I(0xa2,83);I(0xa9,0);L(f'vga_zero{lane}');A(0x9d,BUF);E(0xca);R(0x10,f'vga_zero{lane}')
            put(BUF,(GRID_ROW+lane)*16&255);put(BUF+1,(GRID_ROW+lane)*16>>8);put(BUF+2,16)
            I(0xa2,0);L(f'vga_tile{lane}');E(0x8a,0x0a,0x0a,0x0a,0xa8);A(0xb9,'grid',lane)
            I(0xc9,0);R(0xf0,f'vga_empty{lane}');I(0xc9,55);R(0xf0,f'vga_soft{lane}')
            I(0xc9,92);R(0xf0,f'vga_normal{lane}');I(0xa9,GREEN);j(f'vga_colour{lane}')
            L(f'vga_empty{lane}');I(0xa9,73);j(f'vga_colour{lane}')
            L(f'vga_soft{lane}');I(0xa9,BLUE);j(f'vga_colour{lane}')
            L(f'vga_normal{lane}');I(0xa9,CYAN)
            L(f'vga_colour{lane}');A(0xbc,'tile_col');A(0x99,BUF+4);A(0x99,BUF+5)
            A(0xad,'lane');I(0xc9,lane);R(0xd0,f'vga_skip{lane}')
            A(0xec,'step');R(0xd0,f'vga_skip{lane}');I(0xa9,WHITE);A(0x99,BUF+6)
            L(f'vga_skip{lane}');E(0xe8);I(0xe0,16);R(0xd0,f'vga_tile{lane}')
            js('api_vga_tile_row');far(0xf0,'grid_lost')
            text_packet(f'grid_label{lane}')
        E(0x60)
        L('grid_lost');js('api_vga_gfx_close');put('video',0);E(0x60)
    L('editable');A(0xad,'state');I(0xc9,2);R(0xf0,'not_edit')
    I(0xc9,3);R(0xf0,'not_edit');I(0xc9,5);R(0xf0,'not_edit')
    I(0xa9,1);E(0x60);L('not_edit');I(0xa9,0);E(0x60)
    L('usb_ready');A(0xad,'usb');I(0xc9,1);R(0xf0,'usb_yes');I(0xc9,3);R(0xf0,'usb_yes');I(0xa9,0);E(0x60)
    L('usb_yes');I(0xa9,1);E(0x60)
    L('select_preset')
    for i in range(len(bank)):
        I(0xa9,ord(' ')-32);A(0x8d,SCREEN+40*(preset_row+i)+2)
        A(0xad,'selection');I(0xc9,i);R(0xd0,f'not_sel{i}')
        I(0xa9,ord('>')-32);A(0x8d,SCREEN+40*(preset_row+i)+2)
        L(f'not_sel{i}');I(0xa9,preset_row+i);js('mirror')
    if drum:
        A(0xae,'selection');A(0xbd,'gridlo');A(0x8d,'gridcopy',1)
        A(0xbd,'gridhi');A(0x8d,'gridcopy',2);I(0xa2,GRID_SIZE-1)
        L('gridcopy');A(0xbd,0xffff);A(0x9d,'grid');E(0xca);R(0x10,'gridcopy')
        js('grid_view')
    E(0x60)
    L('status')
    A(0xad,'state');I(0xc9,2);R(0xb0,'state_status');A(0xad,'usb')
    I(0xc9,1);R(0xf0,'state_status');I(0xc9,3);R(0xf0,'state_status')
    I(0xa9,6);j('status_show')
    L('state_status');A(0xad,'state');I(0xc9,6);R(0x90,'status_show');I(0xa9,5)
    L('status_show');A(0xcd,'last_status');R(0xd0,'changed');E(0x60)
    L('changed');A(0x8d,'last_status');E(0xaa)
    A(0xbd,'statlo');A(0x8d,'statcopy',1);A(0xbd,'stathi');A(0x8d,'statcopy',2)
    I(0xa2,19);L('statcopy');A(0xbd,0xffff);A(0x9d,SCREEN+40*19+2);E(0xca);R(0x10,'statcopy')
    I(0xa9,19);js('mirror');E(0x60)
    # Mirror a 40-character Atari row through GFX1 text; no extra framebuffer.
    L('mirror');A(0x8d,'rowno');A(0xad,'video');R(0xd0,'mirror_on');E(0x60)
    L('mirror_on');I(0xa2,83);I(0xa9,0);L('mirror_zero');A(0x9d,BUF);E(0xca);R(0x10,'mirror_zero')
    A(0xae,'rowno');A(0x8e,BUF);A(0xbd,'rowlo');A(0x8d,'mirror_copy',1)
    A(0xbd,'rowhi');A(0x8d,'mirror_copy',2)
    put(BUF+1,20);put(BUF+2,WHITE);put(BUF+3,BLACK)
    A(0xad,'rowno');R(0xd0,'mirror_body');put(BUF+3,BLUE)
    L('mirror_body')
    if not drum:
        A(0xad,'rowno');I(0xc9,19);R(0xd0,'not_status');put(BUF+2,GREEN)
        L('not_status');A(0xad,'rowno');I(0xc9,20);R(0x90,'not_key');put(BUF+3,BLUE)
        L('not_key');A(0xad,'rowno');E(0x38);I(0xe9,preset_row);A(0xcd,'selection')
        R(0xd0,'plain');put(BUF+2,BLACK);put(BUF+3,CYAN);L('plain')
    I(0xa2,39)
    L('mirror_copy');A(0xbd,0xffff);I(0x29,63);E(0x18);I(0x69,32);A(0x9d,BUF+4);E(0xca);R(0x10,'mirror_copy')
    js('api_vga_text');R(0xd0,'mirror_done');js('api_vga_gfx_close');put('video',0)
    L('mirror_done');E(0x60)
    L('failure');js('release');panel.text(19,2,'MUSIC SERVICE ERROR');j('wait_exit')
    L('unavailable');panel.text(19,2,'CHECK MUS1 / VGA FW 0.7.41')
    L('wait_exit');A(0xad,0xd01f);I(0x29,2);R(0xd0,'wait_exit');j('restore')
    L('exit');js('release')
    L('restore');cio(12);put(0x22f,0);js('frame')
    for i,p in enumerate(regs[1:],1):A(0xad,'saved',i);A(0x8d,p)
    A(0xad,'saved');A(0x8d,0x22f);put(CH,255);js('frame');E(0x60)
    L('release');A(0xad,'owner');R(0xf0,'release_video');js('api_music_close');put('owner',0)
    L('release_video');A(0xad,'video');R(0xf0,'released');js('api_vga_gfx_close');put('video',0)
    L('released');E(0x60)
    panel.frame(0x14)
    api.bind(a,BUF,128,'music_probe','music_open','music_play','music_stop','music_close','music_load',
             'vga_gfx_probe','vga_gfx_open','vga_gfx_close','vga_text',*(['vga_tile_row'] if drum else []))
    L('keyboard');E(75,58,155)
    L('saved');E(*bytes(len(regs)))
    for v in ('owner','video','selection','generation','state','usb','lane','step','last_status','tick','heartbeat','key',
              'repeat_flag','remaining','page','limit','rowno','note_index'):L(v);E(0)
    L('pages');E(*map(len,bundles))
    for shift,n in ((0,'cliplo'),(8,'cliphi')):
        L(n)
        for i in range(len(bank)):address_byte(f'clip{i}',bool(shift))
    # Low/high table entries share the assembler's normal label relocations.
    if drum:
        L('grid');E(*bytes(GRID_SIZE))
        L('tile_col');E(*[18+3*i for i in range(16)])
        L('grid_header');E(*Canvas.text(GRID_ROW-1,18,''.join(f'{i+1:02d} ' for i in range(16)),CYAN,BLACK))
        for lane,(label,_) in enumerate(RD6_VOICES):
            L(f'grid_label{lane}');E(*Canvas.text(GRID_ROW+lane,6,label,WHITE,BLACK))
        for shift,n in ((0,'gridlo'),(8,'gridhi')):
            L(n)
            for i in range(len(bank)):address_byte(f'pattern{i}',bool(shift))
        L('gridstart');E(*range(0,GRID_SIZE,24));L('gridend');E(*[min(i+24,GRID_SIZE) for i in range(0,GRID_SIZE,24)])
        L('gridoff');E(*[12+5*(i%24) for i in range(GRID_SIZE)])
        for i,(_,_,_,grid) in enumerate(bank):L(f'pattern{i}');E(*grid)
    if synth:
        L('programs');E(*[p[3] for p in bank]);L('notes');E(60,62,64,65,67,69,71,72)
        L('audpacket');E(*clip_pages([Event(0,0xc1,0),*note_events(0,1,60,300)],350)[0])
    statuses=('USB READY','CLIP LOADED','QUEUED','PLAYING','STOPPED / DONE','USB / CLIP ERROR','WAIT FOR USB')
    for i,s in enumerate(statuses):L('status'+str(i));E(*ui.codes(s.ljust(20)))
    for shift,n in ((0,'statlo'),(8,'stathi')):
        L(n)
        for i in range(len(statuses)):address_byte(f'status{i}',bool(shift))
    for shift,n in ((0,'rowlo'),(8,'rowhi')):
        L(n);E(*[((SCREEN+40*i)>>shift)&255 for i in range(24)])
    for i,pages in enumerate(bundles):
        L(f'clip{i}')
        for p in pages:E(*p)
    code=panel.finish();assert BASE+len(code)<BUF
    data=b'\xff\xff'+seg(BASE,code)+seg(DL,ui.display(SCREEN,DL))+seg(0x2e0,bytes([0,BASE>>8]))
    return (data,dict(a.labels)) if labels else data

def generate(out=OUT,check=False):
    out.mkdir(parents=True,exist_ok=True)
    for name in NAMES:
        p=out/(name+'.COM');data=build(name)
        if check:assert p.read_bytes()==data,name
        else:p.write_bytes(data)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=OUT);p.add_argument('--check',action='store_true')
    args=p.parse_args();generate(args.out,args.check)
