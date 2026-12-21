#!/usr/bin/env python3
"""GAIAVIEW: native 320x96 dual ADSR graphs from the validated SH-01 patch cache."""
import argparse
from pathlib import Path
import pico_ui as ui
import pico_panel as style
import pico_bus
from pico_keyboard import keyboard_bitmap
KEY_DL=0x8480
KEY_BITMAP=0x8500
FONT=0x6400
from asm6502 import ASM, seg
BASE=0x4000; REPLY=0x6000; EDIT_REPLY=0x6c00; SCREEN=0x8000; DL=0x8400; BITMAP=0x9000; TEMPLATE=0x7000
CH=0x2fc; RTC=0x14; WIDTH=320; HEIGHT=96; STRIDE=40

def grid_bitmap():
    b=bytearray(HEIGHT*STRIDE)
    def dot(x,y):b[y*STRIDE+x//8]|=128>>(x%8)
    for panel in (0,160):
        for x in range(8,152):
            for y in (8,86):dot(panel+x,y)
        for y in range(8,87):
            for x in (8,151):dot(panel+x,y)
        for y in (16,32,48,64,78):
            for x in range(12,148,4):dot(panel+x,y)
        for x in range(12,148,16):
            for y in range(16,79,4):dot(panel+x,y)
    return bytes(b)

def envelope_points(a,d,s,r):
    """Normalized parameter geometry, not calibrated seconds or audio amplitude."""
    x=12;points=[(x,78)]
    for v,y in ((a,15),(d,78-(s>>1))):x+=2+(v>>2);points.append((x,y))
    x+=32;points.append((x,points[-1][1]));x+=2+(r>>2);points.append((x,78));return points

from midi_profiles import load as load_profiles
FIELDS=load_profiles()['GAIA']['fields']
EDIT_NAMES=tuple(f['label'] for f in FIELDS)
EDIT_OFFSETS=tuple(f['offset'] for f in FIELDS)

def build(edit=False, library=False, studio=False, dual=False):
    library=library or studio or dual
    edit=edit or library
    base=0x3000 if library or studio else BASE
    REPLY=EDIT_REPLY if edit else 0x6000
    a=ASM(base);L=a.label;E=a.e;A=a.a;I=a.i;R=a.r
    counter=0
    def far(op,label):
        nonlocal counter
        counter+=1;skip=f'skip{counter}';R({0xf0:0xd0,0xd0:0xf0,0x90:0xb0,0xb0:0x90}[op],skip);A(0x4c,label);L(skip)
    def sb(p,v):I(0xa9,v);A(0x8d,p)
    def ld(p,d=0):A(0xad,p,d)
    def st(p):A(0x8d,p)
    def js(p):A(0x20,p)
    def jmp(p):A(0x4c,p)
    panel_ui = style.GraphicPanel(a, SCREEN)
    text = panel_ui.text
    def number(p,row,col):
        ld(p);js('dec');st(SCREEN+row*40+col+2);E(0x8a);st(SCREEN+row*40+col+1);E(0x98);st(SCREEN+row*40+col)
    def request(op):
        I(0xa9,op);js('request');I(0xc9,1);far(0xd0,'fatal')
    regs=[0x22f,0x230,0x231,0x2f3,0x2f4,0x2c5,0x2c6,0x2c8,0x26f]
    L('start');E(0xd8)
    for i,p in enumerate(regs):ld(p);A(0x8d,'saved',i)
    sb(0x22f,0);js('frame');js('reset_graph')
    for p,v in [(0x230,DL&255),(0x231,DL>>8),(0x2f3,2),(0x2f4,FONT>>8),*ui.PALETTE,(0x26f,0),(0x22f,0x22)]:sb(p,v)
    I(0xa2,0);I(0xa9,0);L('clear')
    for p in range(0,1024,256):A(0x9d,SCREEN+p)
    E(0xe8);R(0xd0,'clear');sb(CH,255);sb('tone',1);sb('cache',0)
    name, version = ('GAIASTUDIO','0.2') if studio else ('GAIALIB','0.2') if library else ('GAIA EDIT','0.5') if edit else ('GAIA PATCH VIEW','0.5')
    if dual:
        name,version='MIDISYN SH-01','1.1'
        js('api_vga_gfx_probe');I(0xc9,1);far(0xd0,'nogfx')
        ld(0x6e05);far(0xd0,'nogfx')
    text(0,0,ui.title(name,version))
    text(1,0,'PATCH: ');text(2,0,'TONE 1   WAVE:          1 2 3 SELECT')
    text(3,0,'CUT: ---  RES: ---  AMP: ---  LFO: ---')
    text(4,0,'TEMPORARY PATCH ONLY' if edit else 'NORMALISED ADSR / READ ONLY')
    panel_ui.section(5,'FILTER ENVELOPE     AMP ENVELOPE')
    text(6,0,' A   D   S   R       A   D   S   R')
    text(9,0,ui.options('-/= FIELD </> EDIT U UNDO R RESTORE' if edit else 'RETURN REFRESH / ESC EXIT / NO WRITES'))
    if studio:text(10,0,ui.options('B BACKUP L LOAD / M MOUSE OFF / STICK'))
    elif library:text(10,0,ui.options('B BACKUP / L LOAD D4:GAIA.BAK'))
    text(12,4,'61 KEYS    C2 - C7    MIDDLE C4')
    text(13,8,ui.options('K RETURN TO ENVELOPES'))
    L('refresh');sb('cache',0);js('clear_values')
    if edit:
        sb('field',1);sb('aux',0);sb('dirty',0)
        I(0xa9,14);js('query');I(0xc9,1);far(0xd0,'fw_required')
        for addr,v in ((REPLY+5,3),(REPLY+7,14),(REPLY+8,4),(REPLY+10,0),(REPLY+11,7 if dual else 6),(REPLY+13,1)):
            ld(addr);I(0xc9,v);far(0xd0,'fw_required')
        if dual:
            ld(REPLY+12);I(0xc9,39);far(0x90,'fw_required')
        else:ld(REPLY+12);I(0xc9,5);R(0xf0,'fw_ok');I(0xc9,6);R(0xf0,'fw_ok');I(0xc9,7);R(0xf0,'fw_ok');I(0xc9,8);far(0xd0,'fw_required');L('fw_ok')
    text(8,0,'IDENTIFYING GAIA...                     ');request(1)
    text(8,0,'CAPTURING TEMPORARY PATCH...            ');request(6)
    ld('state');I(0xc9,3);far(0xf0,'capture_complete')
    ld(REPLY+13);I(0xc9,1);far(0xd0,'fatal')
    text(8,0,'REPAIRING MISSING PATCH DATA...         ');request(11)
    ld('state');I(0xc9,3);far(0xd0,'partial')
    L('capture_complete');ld(REPLY+10);I(0xc9,25);far(0xd0,'partial')
    ld(REPLY+13);I(0xc9,0);far(0xd0,'partial')
    ld(REPLY+14);I(0xc9,0x93);far(0xd0,'partial')
    ld(REPLY+15);I(0xc9,0x06);far(0xd0,'partial')
    request(7);sb('cache',1)
    if library:
        for i in range(12):ld(REPLY+10+i);A(0x8d,'patch_name',i)
    I(0xa2,0);L('name');A(0xbd,REPLY+10);I(0xc9,32);R(0x90,'blank');I(0xc9,96);R(0x90,'convert');I(0xc9,127);R(0xb0,'blank');I(0x29,0xdf);L('convert');E(0x38);I(0xe9,32);jmp('name_store');L('blank');I(0xa9,0);L('name_store');A(0x9d,SCREEN+40+7);E(0xe8);I(0xe0,12);R(0xd0,'name')
    L('select');ld('cache');I(0xc9,1);far(0xd0,'key');text(8,0,'READING CACHED TONE...                  ');ld('tone');E(0x18);I(0x69,7);js('request');I(0xc9,1);far(0xd0,'fatal')
    L('render');ld('tone');E(0x18);I(0x69,16);st(SCREEN+2*40+5)
    # Wave type name: eight padded screen-code characters.
    ld(REPLY+10);I(0xc9,7);R(0x90,'waveok');I(0xa9,7);L('waveok');E(0x0a,0x0a,0x0a,0xaa)
    for i in range(8):A(0xbd,'waves',i);st(SCREEN+2*40+15+i)
    for off,col in ((0x0c,5),(0x0f,15),(0x15,25),(0x1d,35)):number(REPLY+10+off,3,col)
    for panel,off in enumerate((0x10,0x17)):
        for i in range(4):number(REPLY+10+off+i,7,panel*20+i*4)
    if not edit:js('reset_graph')
    for panel,off in enumerate((0x10,0x17)):
        if edit:
            # Compare the four cached envelope bytes; only repaint a changed panel.
            ld('graph_valid');I(0xc9,1);R(0xd0,f'graph_new{panel}')
            for i in range(4):
                ld(REPLY+10+off+i);A(0xcd,'graph_previous',panel*4+i);R(0xd0,f'graph_new{panel}')
            jmp(f'graph_done{panel}');L(f'graph_new{panel}')
            for i in range(4):ld(REPLY+10+off+i);A(0x8d,'graph_previous',panel*4+i)
            sb('panel',panel*20);js('reset_panel')
        sb('panel',panel*20);sb('xpos',12);sb('ypos',78)
        # Attack, decay, sustain, release; use time values as horizontal spans.
        for stage in (0,1,2,3):
            if stage==2:I(0xa9,32)
            else:ld(REPLY+10+off+stage);E(0x4a,0x4a,0x18);I(0x69,2)
            E(0x18);A(0x6d,'xpos');st('xend')
            if stage==0:sb('yend',15)
            elif stage in (1,2):
                ld(REPLY+10+off+2);E(0x4a);st('tmp');I(0xa9,78);E(0x38);A(0xed,'tmp');st('yend')
            else:sb('yend',78)
            js('line')
        if edit:L(f'graph_done{panel}')
    if edit:
        sb('graph_valid',1);js('field_label')
        if library:
            ld('lib_note');far(0xf0,'lib_normal')
            for i,msg in enumerate(('BACKUP VERIFIED ON D4:GAIA.BAK','TEMP CONTROLS RESTORED / R REVERTS','FILE ERROR OR INVALID BACKUP','CANCELLED - NO FILE OR MIDI WRITE'),1):
                I(0xc9,i);far(0xd0,f'libmsg{i}');sb('lib_note',0);text(8,0,msg.ljust(40));jmp('key');L(f'libmsg{i}')
            L('lib_normal')
        ld('dirty');far(0xf0,'clean')
        text(8,0,'TEMP EDITED / ESC LEAVES CHANGES        ');jmp('key')
        L('clean');text(8,0,'RETURN READ / ESC EXIT / TEMP ONLY      ');jmp('key')
    else:text(8,0,'CACHED 25/25 BLOCKS / 1683 BYTES        ');jmp('key')
    if edit:
        L('fw_required');text(8,0,'VGA 0.7.41 + GAIA REQUIRED / ESC EXIT   ' if dual else 'FW 0.6.5 TO 0.6.8 REQUIRED             ');jmp('key')
    L('partial');sb('cache',0);js('clear_values');text(8,0,'INCOMPLETE PATCH - RETURN TO RETRY      ');jmp('key')
    L('fatal');sb('cache',0);
    if edit:sb('dirty',0)
    js('clear_values');text(8,0,'ERROR: SIO --- / GAIA STATE ---         ');number(0x303,8,11);number('state',8,28);jmp('key')
    L('clear_values');js('reset_graph');
    if edit:sb('graph_valid',0)
    if library:text(11,0,' '*40)
    text(1,0,'PATCH:                 ');text(1,23,ui.options('K 61 KEYS'));text(2,0,'TONE -   WAVE: ---      1 2 3 SELECT    ');text(3,0,'CUT: ---  RES: ---  AMP: ---  LFO: ---');text(7,0,'--- --- --- ---     --- --- --- ---     ');
    if edit:text(4,0,'TEMPORARY PATCH ONLY                    ')
    E(0x60)
    L('key')
    if dual:
        js('vpaint');far(0xf0,'nogfx');ld(0x13);st('heartbeat')
        L('waitkey');ld(0x13);E(0x38);A(0xed,'heartbeat');I(0xc9,8);R(0x90,'readkey')
        js('api_vga_gfx_probe');far(0xf0,'nogfx');ld(0x13);st('heartbeat');ld(0x6e05);R(0xf0,'key')
        L('readkey')
    ld(CH);I(0xc9,255);
    if studio:
        R(0xd0,'got_key');js('studio_poll');I(0xc9,255);L('got_key')
    R(0xf0,'waitkey' if dual else 'key');E(0x48);sb(CH,255);E(0x68);
    if library:
        E(0x48);ld('lib_pending');R(0xf0,'lib_not_pending');E(0x68);jmp('lib_confirm');L('lib_not_pending');E(0x68)
        I(0xc9,0x15);far(0xf0,'lib_backup_prompt');I(0xc9,0x00);far(0xf0,'lib_load_prompt')
    I(0xc9,5);R(0xd0,'no_keys')
    ld(0x230);I(0x49,128);st(0x230);jmp('waitkey' if dual else 'key')
    L('no_keys')
    if studio:I(0xc9,0x25);far(0xf0,'studio_toggle')
    I(0xc9,28);far(0xf0,'exit');I(0xc9,12);far(0xf0,'refresh_key' if edit else 'refresh')
    for i,k in enumerate((31,30,26),1):I(0xc9,k);R(0xd0,f'key{i}');sb('tone',i);jmp('select');L(f'key{i}')
    if edit:
        # -/= select an editing field, </> change the field by one; U and R
        # are explicit operations on the Pico's verified edit history.
        for key,target in (*ui.vertical_keys('prev_field','next_field'),(0x37,'increase'),(0x36,'decrease'),(0x87,'increase'),(0x86,'decrease'),(0x0b,'undo'),(0x28,'restore')):
            I(0xc9,key);far(0xf0,target)
        jmp('key')
        L('refresh_key');ld('dirty');far(0xf0,'refresh')
        text(8,0,'RESTORE FIRST OR ESC LEAVES EDITS       ');jmp('key')
        L('next_field');ld('cache');I(0xc9,1);far(0xd0,'key');ld('field');E(0x18);I(0x69,1);I(0xc9,13);R(0x90,'set_field');I(0xa9,0);jmp('set_field')
        L('prev_field');ld('cache');I(0xc9,1);far(0xd0,'key');ld('field');R(0xd0,'prev_nonzero');I(0xa9,13);L('prev_nonzero');E(0x38);I(0xe9,1)
        L('set_field');E(0x48);js('unhighlight')
        if dual:ld('field');st('idx')
        E(0x68);st('field');js('field_label')
        if dual:
            js('paint_one');ld('field');st('idx');js('paint_one');jmp('waitkey')
        else:jmp('key')
        L('field_label');ld('field');E(0x0a,0x0a,0x0a,0x0a,0xaa)
        for i in range(16):A(0xbd,'edit_names',i);I(0x09,128);st(SCREEN+4*40+6+i)
        text(4,0,'EDIT: ');text(4,22,'= ')
        A(0xae,'field');A(0xbd,'edit_offsets');E(0xaa);A(0xbd,REPLY+10);st('field_value');number('field_value',4,24)
        # A ten-cell value bar; waveform is categorical so omit its bar.
        I(0xa2,0);L('meter');ld('field');R(0xf0,'meter_empty')
        ld('field_value');A(0xdd,'meter_limits');R(0x90,'meter_empty');I(0xa9,128);jmp('meter_store')
        L('meter_empty');I(0xa9,0);L('meter_store');A(0x9d,SCREEN+4*40+30);E(0xe8);I(0xe0,10);R(0xd0,'meter')
        I(0xa9,128);jmp('highlight')
        L('unhighlight');I(0xa9,0)
        L('highlight');st('hilite');A(0xae,'field')
        for table,operand in (('hilite_lo',1),('hilite_hi',2)):
            A(0xbd,table);A(0x8d,'hl_read',operand);A(0x8d,'hl_write',operand)
        ld('field');R(0xd0,'hl_number');I(0xa9,8);jmp('hl_length');L('hl_number');I(0xa9,3);L('hl_length');st('hl_len');I(0xa0,0);L('hl_loop');L('hl_read');A(0xb9,SCREEN);I(0x29,127);A(0x0d,'hilite');L('hl_write');A(0x99,SCREEN);E(0xc8);A(0xcc,'hl_len');R(0xd0,'hl_loop');E(0x60)
        L('increase');ld('cache');I(0xc9,1);far(0xd0,'key');ld('field');R(0xd0,'max127');I(0xa9,6);jmp('max_set');L('max127');I(0xa9,127);L('max_set');A(0xcd,'field_value');far(0x90,'key');far(0xf0,'key');ld('field_value');E(0x18);I(0x69,1);jmp('apply')
        L('decrease');ld('cache');I(0xc9,1);far(0xd0,'key');ld('field_value');far(0xf0,'key');E(0x38);I(0xe9,1)
        L('apply');st('aux');ld('tone');E(0xaa);A(0xbd,'edit_bases');E(0x18);A(0x6d,'field');st('edit_command');text(8,0,'VERIFYING TEMPORARY EDIT...             ');ld('edit_command');js('request');I(0xc9,1);far(0xd0,'edit_error');sb('dirty',1);jmp('select')
        L('undo');ld('cache');I(0xc9,1);far(0xd0,'key');text(8,0,'VERIFYING UNDO...                       ');I(0xa9,12);js('request');I(0xc9,1);far(0xd0,'edit_error');jmp('select')
        L('restore');ld('cache');I(0xc9,1);far(0xd0,'key');text(8,0,'RESTORING EDITED PARAMETERS...          ');I(0xa9,13);js('request');I(0xc9,1);far(0xd0,'edit_error');sb('dirty',0);jmp('select')
        L('edit_error');sb('cache',0);sb('dirty',0);js('clear_values');text(8,0,'EDIT UNCERTAIN - CHECK GAIA / RETURN    ')
        text(1,0,'SIO --- STATE ---                       ');number(0x303,1,4);number('state',1,14)
        ld(0x303);I(0xc9,1);far(0xd0,'unknown_edit')
        ld('state');I(0xc9,4);far(0xd0,'unknown_edit')
        ld(REPLY+7);A(0xcd,'op');far(0xd0,'unknown_edit')
        ld(REPLY+8);I(0xc9,7);far(0xd0,'unknown_edit')
        text(1,0,'REASON --- STAGE ---                    ');number(REPLY+10,1,7);number(REPLY+11,1,17)
        text(2,0,'BLOCK --- OFFSET ---                    ');number(REPLY+12,2,6);number(REPLY+13,2,17)
        text(3,0,'EXPECTED --- ACTUAL ---                 ');number(REPLY+14,3,9);number(REPLY+15,3,20)
        ld(REPLY+16);I(0xc9,2);far(0xf0,'rejected_edit');I(0xc9,0);far(0xd0,'attempted_edit')
        text(4,0,'NO DT1 WRITE ATTEMPTED                  ');jmp('key')
        L('rejected_edit');text(2,0,'REQUEST OP --- VALUE ---                ');number(REPLY+12,2,11);number(REPLY+13,2,21)
        text(4,0,'REQUEST REJECTED - CHECK GAIA           ');jmp('key')
        L('attempted_edit');text(4,0,'DT1 MAY HAVE REACHED GAIA               ');jmp('key')
        L('unknown_edit');text(2,0,'OP --- VALUE --- PHASE ---              ');number('op',2,3);number('sent_aux',2,13);number('phase',2,23)
        text(4,0,'WRITE STATUS UNKNOWN - CHECK GAIA      ');jmp('key')
    if library:
        from gaia_library_ui import emit_library
        emit_library(a,L,E,A,I,R,far,sb,ld,st,js,jmp,text,REPLY,EDIT_OFFSETS,panel_ui)
    if studio:
        from gaia_studio_input import emit_input
        emit_input(L,E,A,I,R,far,sb,ld,st,js,jmp,text)
    jmp('key')
    if dual:
        L('nogfx');text(8,0,'VGA ERROR / ESC THEN RUN VGA8DIAG')
        L('vwait');ld(CH);I(0xc9,28);R(0xd0,'vwait')
    L('exit')
    if dual:js('vclose')
    sb(0x22f,0);js('frame')
    # Same CIO E: reset as SONGTUT: bitmap/template may overwrite old editor RAM.
    sb(0x342,12);I(0xa2,0);js(0xe456);E(0xd8)
    a.lo(0xa9,'editor');st(0x344);a.lo(0xa9,'editor',True);st(0x345)
    for p,v in [(0x342,3),(0x34a,12),(0x34b,0),(0x348,0),(0x349,0)]:sb(p,v)
    I(0xa2,0);js(0xe456);E(0xd8,0x98);I(0x29,128);R(0xd0,'fallback')
    for p,v in [(0x342,11),(0x348,0),(0x349,0)]:sb(p,v)
    I(0xa2,0);I(0xa9,0x7d);js(0xe456);E(0xd8)
    for i in (5,6,7,8):ld('saved',i);st(regs[i])
    jmp('exit_done');L('fallback')
    for i,p in enumerate(regs[1:],1):ld('saved',i);st(p)
    ld('saved');st(0x22f);L('exit_done');sb(CH,255);js('frame');E(0x60)
    L('editor');E(*b'E:\x9b')
    panel_ui.frame(RTC)
    L('request');st('op')
    if edit:
        sb('phase',0);ld('aux');st('sent_aux');ld('op')
    js('query')
    if edit:
        E(0x48);sb('aux',0);E(0x68)
        I(0xc9,1);far(0xd0,'badreq')
        ld('op');I(0xc9,12);R(0x90,'initial_ok')
        ld('state');I(0xc9,4);far(0xf0,'badreq')
        L('initial_ok');I(0xa9,1)
    I(0xc9,1);R(0xd0,'badreq');sb('rounds',8 if edit else 4);sb('tries',240)
    L('poll');
    if edit:sb('phase',1)
    I(0xa9,0);js('query');I(0xc9,1);R(0xd0,'badreq');ld(REPLY+5);I(0xc9,3);R(0xf0,'done');I(0xc9,4);R(0xf0,'errorstate');ld(CH);I(0xc9,28);R(0xf0,'badreq');js('frame');A(0xce,'tries');R(0xd0,'poll');sb('tries',240);A(0xce,'rounds');R(0xd0,'poll');L('badreq');I(0xa9,0);E(0x60)
    # Dump and recovery operations may return a valid partial summary in ERROR.
    L('errorstate');ld('op');I(0xc9,6);R(0xf0,'done');I(0xc9,11);R(0xd0,'badreq')
    L('done');ld(REPLY+7);A(0xcd,'op');R(0xd0,'badreq');ld('op');
    if edit:I(0xc9,12);R(0xb0,'edit_ack')
    I(0xc9,1);R(0xd0,'notid');I(0xa9,0);jmp('checklen');L('notid');I(0xc9,7);R(0xd0,'notcommon');I(0xa9,61);jmp('checklen');L('notcommon');I(0xc9,6);R(0xf0,'isdump');I(0xc9,11);R(0xf0,'isdump');I(0xa9,62);jmp('checklen');L('isdump');I(0xa9,56);L('checklen');A(0xcd,REPLY+8);R(0xd0,'badreq');I(0xa9,1);E(0x60)
    if edit:L('edit_ack');I(0xa9,0);jmp('checklen')
    pico_bus.emit(a,'query','gaia',REPLY,state='state',high='aux' if edit else 0)
    # Convert a byte into 3 decimal screen-code digits in Y, X, A.
    L('dec');I(0xa0,16);I(0xa2,16);L('hund');I(0xc9,100);R(0x90,'tens');E(0x38);I(0xe9,100);E(0xc8);jmp('hund');L('tens');I(0xc9,10);R(0x90,'ones');E(0x38);I(0xe9,10);E(0xe8);jmp('tens');L('ones');E(0x18);I(0x69,16);E(0x60)
    L('reset_graph');I(0xa2,0);L('copygraph')
    for p in range(0,HEIGHT*STRIDE,256):A(0xbd,TEMPLATE+p);A(0x9d,BITMAP+p)
    E(0xe8);R(0xd0,'copygraph');E(0x60)
    if edit:
        # Copy just twenty bytes on each bitmap row; the other ADSR stays untouched.
        L('reset_panel');I(0xa2,0);L('panel_row')
        A(0xbd,'rowlo');A(0x8d,'panel_load',1);A(0x8d,'panel_store',1)
        A(0xbd,'rowhi');A(0x8d,'panel_store',2);E(0x38);I(0xe9,0x20);A(0x8d,'panel_load',2)
        ld('panel');E(0xa8,0x18);I(0x69,20);st('panel_end')
        L('panel_bytes');L('panel_load');A(0xb9,TEMPLATE);L('panel_store');A(0x99,BITMAP);E(0xc8);A(0xcc,'panel_end');R(0xd0,'panel_bytes')
        E(0xe8);I(0xe0,HEIGHT);R(0xd0,'panel_row');E(0x60)
    # Plot local x=0..159 with per-panel byte offset. Self-modified absolute,Y operands avoid ZP conflicts.
    L('pixel');A(0xae,'ypos');A(0xbd,'rowlo');A(0x8d,'pixload',1);A(0x8d,'pixstore',1);A(0xbd,'rowhi');A(0x8d,'pixload',2);A(0x8d,'pixstore',2)
    ld('xpos');E(0x4a,0x4a,0x4a,0x18);A(0x6d,'panel');E(0xa8)
    ld('xpos');I(0x29,7);E(0xaa);A(0xbd,'masks');st('mask')
    L('pixload');A(0xb9,BITMAP);A(0x0d,'mask');L('pixstore');A(0x99,BITMAP);E(0x60)
    # X-monotonic integer line; fill steep vertical steps, no floating point.
    L('line');ld('xend');E(0x38);A(0xed,'xpos');st('dx');ld('yend');E(0x38);A(0xed,'ypos');R(0xb0,'down');I(0x49,255);E(0x18);I(0x69,1);st('dy');sb('dir',255);jmp('lineinit');L('down');st('dy');sb('dir',1)
    L('lineinit');sb('err',0);L('lineloop');js('pixel');ld('xpos');A(0xcd,'xend');R(0xf0,'lineout');A(0xee,'xpos');ld('err');E(0x18);A(0x6d,'dy');st('err')
    L('steep');ld('err');A(0xcd,'dx');R(0x90,'lineloop');E(0x38);A(0xed,'dx');st('err');ld('ypos');E(0x18);A(0x6d,'dir');st('ypos');js('pixel');jmp('steep');L('lineout');E(0x60)
    L('waves');E(*(ord(c)-32 for w in ('SAW','SQUARE','PULSE','TRI','SINE','NOISE','SUPERSAW','UNKNOWN') for c in w.ljust(8)))
    L('rowlo');E(*((BITMAP+y*STRIDE)&255 for y in range(HEIGHT)));L('rowhi');E(*((BITMAP+y*STRIDE)>>8 for y in range(HEIGHT)));L('masks');E(128,64,32,16,8,4,2,1)
    for name in ('state','op','tries','rounds','cache','tone','tmp','panel','xpos','ypos','xend','yend','dx','dy','dir','err','mask'):L(name);E(0)
    if edit:
        L('edit_names');E(*(ord(c)-32 for name in EDIT_NAMES for c in name.ljust(16)))
        L('edit_offsets');E(*EDIT_OFFSETS);L('edit_bases');E(0,0x20,0x2d,0x3a)
        coords=[(2,15),(3,5),(3,15),(3,25),(3,35)]+[(7,p*20+i*4) for p in range(2) for i in range(4)]
        L('hilite_lo');E(*((SCREEN+r*40+c)&255 for r,c in coords))
        L('hilite_hi');E(*((SCREEN+r*40+c)>>8 for r,c in coords))
        L('meter_limits');E(*ui.thresholds(10,127))
        L('graph_previous');E(*([0]*8))
        for name in ('field','field_value','aux','dirty','edit_command','sent_aux','phase','graph_valid','panel_end','hilite','hl_len'):L(name);E(0)
    L('saved');E(*([0]*len(regs)))
    if dual:
        from dual_vga import synth
        synth(a,SCREEN,REPLY)
    code=panel_ui.finish();assert base+len(code)<=min(REPLY,FONT)
    dl=ui.display(SCREEN, DL, BITMAP, 6, HEIGHT);bmp=grid_bitmap()
    # Both lists are in page $84. One low-byte store switches the OS
    # shadow at VBL. Keep graph and keyboard resident and disjoint.
    source=keyboard_bitmap()
    keys=b''.join(source[y*40:y*40+40] for y in range(4,84) if y%5)
    textrows=SCREEN+12*40
    keydl=bytes([0x70]*3+[0x42,0,0x80]+[2]*4+
                [0x42,textrows&255,textrows>>8]+[0x70]*2+
                [0x4f,0,KEY_BITMAP>>8]+[15]*63+[0x70]*2+
                [0x42,(textrows+40)&255,(textrows+40)>>8]+
                [0x42,(SCREEN+280)&255,(SCREEN+280)>>8]+[2]*4+
                [0x41,KEY_DL&255,KEY_DL>>8])
    assert DL+len(dl)<=KEY_DL and KEY_DL+len(keydl)<=KEY_BITMAP
    assert len(keys)==64*40 and KEY_BITMAP+len(keys)<=BITMAP
    return b'\xff\xff'+seg(KEY_DL,keydl)+seg(KEY_BITMAP,keys)+seg(base,code)+panel_ui.font_segment(FONT)+seg(REPLY,bytes(76))+seg(SCREEN,bytes(1024))+seg(DL,dl)+seg(BITMAP,bmp)+seg(TEMPLATE,bmp)+seg(0x2e0,bytes([base&255,base>>8])),a.labels
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output',type=Path,nargs='?',default=Path('GAIAVIEW.XEX'));p.add_argument('--edit',action='store_true');p.add_argument('--library',action='store_true');p.add_argument('--studio',action='store_true');args=p.parse_args();data,_=build(args.edit,args.library,args.studio);args.output.write_bytes(data);print(args.output,len(data),'bytes')
