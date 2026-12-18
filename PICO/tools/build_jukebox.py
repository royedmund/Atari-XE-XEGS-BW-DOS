#!/usr/bin/env python3
"""JUKEBOX V1.0: ANTIC 2 text and GTIA player/missile MIDI meters for the Pico SD MIDI player."""
import argparse
from pathlib import Path
import pico_ui as ui
import pico_bus
import jukebox_layout as layout
from midi_profiles import load as registry, record
from asm6502 import ASM, seg

BASE=0x4000
SCREEN=0x8000
DL=0x8400
BLUE=0x82
TEXT_LUMA=ui.INK
PMBASE=0x7800 # 2 KiB aligned; between the SIO buffer and screen
PM_PLAYERS=PMBASE+0x400
PM_COLORS=(0xca,0x1e,0x3a,0x6c)
PM_MASKS=(0x80,0x20,0x08,0x02) # double-width, one bit lit per 4-clock channel
PM_BOTTOM=32+104
PM_TOP=PM_BOTTOM-12*4
CACHE=0x9000
BUF=0x7000
META=BUF+80  # keep the current TRK! state intact during a time query
CH=0x02fc
RTC=0x14 # low byte of OS RTCLOK (vertical blank counter)
PALNTS=0x62 # 0 NTSC, 1 PAL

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
    panel_ui = ui.UI(a, SCREEN)
    txt = panel_ui.text
    models=registry()
    targets=[models[k] for k in ('GAIA','SC55','FB01','EMT10','GM')]
    keys=(31,30,26,24,29)
    services = ('profile_current','profile_select','midi_stop','midi_peaks','midi_play','midi_play_no_drums')
    def check():
        I(0xc9,1); R(0xd0,'fatal')
    def request():
        jsr('reset_time');jsr('clear_wait');setb('intent',1);setb('pending',1);jsr('pico_midi_stop');check()
    regs=[0x22f,0x230,0x231,0x2f3,0x2f4,0x2c4,0x2c5,0x2c6,0x2c7,0x2c8,0x26f,0x2c0,0x2c1,0x2c2,0x2c3]
    L('start');E(0xd8)
    for i,p in enumerate(regs):load(p);store('saved',i)
    # Own PMG only from a plain text/DOS environment. Do not clobber an
    # already active player/missile DMA configuration (write-only registers).
    load('saved');I(0x29,0x0c);R(0xf0,'display_ok');E(0x60)
    L('display_ok');setb(0x22f,0);jsr('frame')
    setb(0xd01d,0) # GRACTL off while setting up
    setb(0xd407,PMBASE>>8);setb(0xd01c,0) # PMBASE, VDELAY
    for player,color in enumerate(PM_COLORS):
        setb(0xd000+player,57+20*player) # centre bars over grouped labels
        setb(0xd008+player,1) # double-width player
    jsr('palette')
    I(0xa2,0);I(0xa9,0);L('pm_clear')
    for offset in range(0x300,0x800,0x100):A(0x9d,PMBASE+offset)
    E(0xe8);R(0xd0,'pm_clear')
    for p,v in [(0x230,DL&255),(0x231,DL>>8),(0x2f3,2),(0x2f4,layout.FONT>>8),
                # ANTIC 2: PF2 supplies text background hue/luma, PF1 text luma.
                # COLBK supplies the overscan border. Keep unused PF0/PF3 unchanged.
                (0x2c5,TEXT_LUMA),(0x2c6,BLUE),
                (0x2c8,BLUE)]:setb(p,v)
    setb(0xd01d,2);setb(0x22f,0x3a) # single-line player DMA + normal screen
    I(0xa2,0);I(0xa9,0);L('clear')
    for p in range(0,1024,256):A(0x9d,SCREEN+p)
    E(0xe8);R(0xd0,'clear')
    for row in range(1,len(layout.ROWS)):
        setb(SCREEN+40*row,layout.LEFT)
        setb(SCREEN+40*row+39,layout.RIGHT)
        if 3<=row<=10:setb(SCREEN+40*row+22,layout.DIVIDER)
    txt(0,0,bytes(v|128 for v in ui.title('MIDI JUKEBOX','1.0')))
    for row,col,s in [(2,26,'RD-6 CH10 ON '),(3,1,'MIDI ACTIVITY'),(3,23,'TRACK LIST'),
                      (10,2,'1234 5678 9ABC DEFG'),(11,13,'--/--'),
                      (13,1,'RANDOM OFF'),(13,16,'LOOP OFF'),(13,30,'SKIP ON '),
                      (14,1,'P PLAY    SPACE STOP   N NEXT   B PREV'),
                      (15,1,'R RANDOM   L LOOP   S SKIP   F DIRS'),
                      (16,1,'D RD-6 CH10 ON '),(16,21,'U UP'),(16,30,'ESC EXIT')]:
        txt(row,col,ui.options(s) if row>=14 else s)
    setb(SCREEN+481,layout.CAP_L);setb(SCREEN+518,layout.CAP_R)
    jsr('tabs')
    jsr('reset_time')
    setb('mute10',0);setb(CH,255);setb('intent',0);setb('pending',0);setb('random',0);setb('loopflag',0)
    setb('selected',0);setb('pos',0);setb('skipflag',1);setb('bad_run',0)
    jsr('pico_midi_peaks');check()
    # Do not take over a player that is already active.
    load(BUF+4);I(0xc9,3);R(0xf0,'busy')
    load(BUF+7);I(0xc9,2);R(0xf0,'busy')
    jsr('profile_read')
    # Probe the folder protocol; old firmware still offers its flat list.
    setb('folder_ok',0);setb('view',0);setb('dir_op',1)
    I(0xa9,0);jsr('pico_midi_directory');I(0xc9,1);R(0xd0,'legacy_directory')
    setb('folder_ok',1);setb('dir_op',2);jmp('list_loaded')
    L('legacy_directory');txt(15,30,'        ');txt(16,21,'    ');setb('dir_op',0);I(0xa9,0);jsr('pico_midi_directory');check()
    L('list_loaded');load(BUF+4);R(0xd0,'direrror')
    load(BUF+5);I(0xc9,65);R(0xb0,'fatal');store('count')
    load(BUF+7);I(0x29,2);store('parent')
    txt(11,18,' ');load(BUF+7);I(0x29,1);R(0xf0,'no_more');txt(11,18,'+')
    L('no_more');load('count');jsr('decimal');store(SCREEN+11*40+17);E(0x8a);store(SCREEN+11*40+16)
    # Header is the current folder, not the selected file. Full names scroll
    # in the six-row list. Use the same list and cache for folder navigation.
    load('folder_ok');R(0xf0,'header_done')
    load('view');R(0xf0,'track_header')
    txt(3,23,'F ');txt(14,1,ui.options('P OPEN'));txt(15,30,ui.options('F TRACKS'));jmp('header_copy')
    L('track_header');txt(3,23,'T ');txt(14,1,ui.options('P PLAY'));txt(15,30,ui.options('F DIRS  '))
    L('header_copy');I(0xa2,0);L('header_char');A(0xbd,BUF+8);jsr('char');A(0x9d,SCREEN+3*40+25);E(0xe8);I(0xe0,14);R(0xd0,'header_char')
    L('header_done');setb('selected',0);setb('pos',0);setb('bad_run',0);setb('fetch',0)
    jsr('clear_meters')
    setb('scroll_max',0)
    load('count');R(0xf0,'list_empty')
    L('fetch_loop');load('fetch');E(0xaa,0xe8,0x8a);jsr('pico_midi_directory');check()
    load(BUF+4);R(0xd0,'direrror')
    load('fetch');E(0xaa);E(0x8a);A(0x9d,'order')
    A(0xbd,'cachelo');store('cache_write',1);A(0xbd,'cachehi');store('cache_write',2)
    I(0xa2,0);L('copy_name');A(0xbd,BUF+8);jsr('char')
    L('cache_write');A(0x9d,CACHE);E(0xe8);I(0xe0,32);R(0xd0,'copy_name')
    A(0xee,'fetch');load('fetch');A(0xcd,'count');R(0x90,'fetch_loop')
    load('view');R(0xd0,'show_folders')
    load('random');R(0xf0,'show_tracks');jsr('shuffle')
    L('show_tracks');txt(11,3,'READY   ');jsr('list');jmp('main')
    L('show_folders');txt(11,3,'FOLDERS ');jsr('list');jmp('main')
    L('list_empty');jsr('list');txt(11,13,'--')
    load('view');R(0xf0,'empty')
    txt(11,3,'NO DIRS ');jmp('main')
    L('busy');txt(11,3,'BUSY    ');jmp('wait_exit')
    L('empty');txt(11,3,'NO MIDI ');jmp('main')
    L('direrror');txt(11,3,'DIR ERR ');jmp('wait_exit')
    # Folder navigation is explicit and allowed only after playback (including
    # the Pico's USB cleanup and loading) has stopped. Never change the snapshot
    # under an in-flight select or automatic error skip.
    L('folderkey');jsr('nav_ready');R(0xf0,'idle')
    load('view');I(0x49,1);store('view');jmp('reload_view')
    L('upkey');load('parent');R(0xf0,'idle')
    jsr('nav_ready');R(0xf0,'idle')
    setb('dir_op',5);I(0xa9,0);jmp('navigate')
    L('openkey');load('view');R(0xf0,'idle')
    load('count');R(0xf0,'idle');jsr('nav_ready');R(0xf0,'idle')
    setb('dir_op',4);load('selected');E(0x18);I(0x69,1)
    L('navigate');jsr('pico_midi_directory');check()
    load(BUF+4);R(0xd0,'nav_rejected')
    setb('view',0);setb('dir_op',2);jmp('list_loaded')
    L('nav_rejected');load(BUF+4);I(0xc9,4);R(0xd0,'nav_error')
    # Retain the current selection and list on a failed navigation.
    txt(11,3,'PATH MAX');jmp('nav_restore')
    L('nav_error');txt(11,3,'DIR ERR ')
    L('nav_restore');load('view');E(0x18);I(0x69,2);store('dir_op');jmp('idle')
    L('reload_view');load('view');E(0x18);I(0x69,2);store('dir_op')
    I(0xa9,0);jsr('pico_midi_directory');check();jmp('list_loaded')
    L('nav_ready');load('intent');R(0xd0,'nav_no')
    load('folder_ok');R(0xd0,'nav_status')
    txt(11,3,'NEED 714');I(0xa9,0);E(0x60)
    L('nav_status');jsr('pico_midi_peaks');I(0xc9,1);R(0xd0,'nav_no')
    load(BUF+7);I(0xc9,2);R(0xf0,'nav_no')
    load(BUF+4);I(0xc9,1);R(0xf0,'nav_no');I(0xc9,3);R(0xf0,'nav_no')
    I(0xa9,1);E(0x60)
    L('nav_no');I(0xa9,0);E(0x60)
    L('clear_meters');I(0xa2,0);I(0xa9,0);L('clear_players')
    for offset in range(0x400,0x800,0x100):A(0x9d,PMBASE+offset)
    E(0xe8);R(0xd0,'clear_players')
    for i in range(16):store('levels',i)
    E(0x60)
    L('main');load(CH);I(0xc9,255);R(0xf0,'poll')
    store('keycode');setb(CH,255);load('keycode')
    I(0xc9,28);R(0xf0,'exit')
    I(0xc9,58);R(0xf0,'drumkey')
    I(0xc9,56);R(0xf0,'folderkey') # F
    I(0xc9,11);R(0xf0,'upkey') # U
    I(0xc9,12);R(0xf0,'openkey') # Return in folder view
    for i,key in enumerate(keys):
        I(0xc9,key);R(0xf0,'device'+str(i))
    load('count');R(0xf0,'idle');load('keycode')
    for key,target in [(10,'playkey'),(33,'stopkey'),(35,'nextkey'),
                       (21,'prevkey'),(40,'randomkey'),(0,'loopkey'),(62,'skipkey')]:
        I(0xc9,key);R(0xf0,target)
    jmp('poll')
    L('playkey');load('view');R(0xd0,'openkey');load('intent');R(0xd0,'poll');jsr('profile_read');setb('bad_run',0);request();jmp('poll')
    L('stopkey');jsr('clear_wait');setb('intent',0);setb('pending',0);jsr('pico_midi_stop');check();jmp('poll')
    L('nextkey');jsr('next_manual');jmp('change')
    L('prevkey');load('pos');R(0xd0,'dec_pos');load('count');store('pos')
    L('dec_pos');A(0xce,'pos');jsr('choose');jmp('change')
    L('change');jsr('clear_wait');setb('bad_run',0);jsr('list');load('intent');R(0xf0,'poll');request();jmp('poll')
    L('randomkey');load('view');R(0xd0,'idle');load('random');I(0x49,1);store('random');R(0xf0,'sequential')
    jsr('shuffle');txt(13,8,'ON ');jmp('poll')
    L('sequential');I(0xa2,0);L('seqfill');E(0x8a);A(0x9d,'order');E(0xe8);A(0xec,'count');R(0x90,'seqfill')
    load('selected');store('pos');txt(13,8,'OFF');jmp('poll')
    L('loopkey');load('loopflag');I(0x49,1);store('loopflag');R(0xf0,'loopoff')
    txt(13,21,'ON ');jmp('poll')
    L('loopoff');txt(13,21,'OFF');jmp('poll')
    L('drumkey');load('intent');R(0xd0,'poll')
    load('mute10');I(0x49,1);store('mute10');R(0xf0,'drums_on')
    txt(2,36,'OFF');txt(16,13,'OFF');jmp('idle')
    L('drums_on');txt(2,36,'ON ');txt(16,13,'ON ');jmp('idle')
    L('skipkey');load('skipflag');I(0x49,1);store('skipflag');R(0xf0,'skipoff')
    txt(13,35,'ON ');jmp('poll')
    L('skipoff');txt(13,35,'OFF');jmp('poll')
    # No profile traffic in the meter loop or during auto-advance.
    for i,d in enumerate(targets):
        L('device'+str(i));load('intent');R(0xd0,'poll')
        I(0xa2,d['id']);A(0x8e,'wanted');jsr('pico_profile_select')
        jsr('profile_check');jmp('idle')
    tabs=[(1,' 1 GAIA '),(11,'2 SC-55'),(21,'3 FB-01'),(31,'4 EMT-10')]
    L('tabs')
    for col,title in tabs:txt(1,col,title)
    E(0x60)
    L('profile_read');setb('wanted',0);jsr('pico_profile_current')
    L('profile_check');E(0x48);jsr('tabs');E(0x68);I(0xc9,1);R(0xd0,'profile_missing')
    for offset,value in ((5,3),(7,16),(8,59),(10,1)):
        load(BUF+offset);I(0xc9,value);R(0xd0,'profile_bad')
    load('wanted');R(0xf0,'profile_id')
    A(0xcd,BUF+11);R(0xd0,'profile_bad')
    L('profile_id');load(BUF+11);R(0xf0,'profile_none')
    for d in targets:
        I(0xc9,d['id']);R(0xf0,'target'+str(d['id']))
    def banner(value):
        txt(2,1,value.ljust(24));E(0x60)
    banner('OTHER DEVICE / 1-5')
    L('profile_none');banner('NO PROFILE / 1-4 OR 5 GM')
    L('profile_missing');load('wanted');I(0xc9,8);R(0xd0,'offline')
    banner('GM NEEDS FW 0.7.9+')
    L('offline');banner('PROFILE OFFLINE')
    L('profile_bad');banner('CONFIG MISMATCH')
    for d in targets:
        tag='target'+str(d['id'])
        L(tag);I(0xa2,57)
        L(tag+'cmp');A(0xbd,BUF+10);A(0xdd,tag+'data');R(0xd0,'profile_bad')
        E(0xca);a.r(0x10,tag+'cmp')
        name=d['label']
        if d['id']<=4:
            col,title=tabs[d['id']-1]
            txt(1,col,bytes(v|128 for v in ui.codes(title)))
        else:
            name='5 GENERAL MIDI'
        load(BUF+68);I(0xc9,255);R(0xd0,tag+'auto')
        banner(name)
        L(tag+'auto')
        if d['identity']:
            lo,hi=d['identity']['address']
            I(0xc9,lo);R(0x90,'profile_bad')
            I(0xc9,hi+1);R(0xb0,'profile_bad')
            jsr('hex');store(SCREEN+80+24);E(0x8a);store(SCREEN+80+23)
            txt(2,1,name.ljust(13)+'ID MATCH ');E(0x60)
        else:
            jmp('profile_bad')
        L(tag+'data');E(*record(d))
    # Only redraw the 14 highlighted characters when the VBI interval elapses.
    L('scroll');load('scroll_max');R(0xf0,'scroll_end')
    load(RTC);E(0x38);A(0xed,'scroll_clock');A(0xcd,'delay');R(0x90,'scroll_end')
    load(RTC);store('scroll_clock');setb('delay',10)
    load('offset');A(0xcd,'scroll_max');R(0x90,'forward')
    setb('offset',0);jmp('pause_scroll')
    L('forward');A(0xee,'offset');load('offset');A(0xcd,'scroll_max');R(0xd0,'scroll_draw')
    L('pause_scroll');setb('delay',55)
    L('scroll_draw');A(0xae,'offset');I(0xa0,1)
    L('scroll_src');A(0xbd,CACHE);I(0x09,128)
    L('scroll_dst');A(0x99,SCREEN);E(0xe8,0xc8);I(0xc0,15);R(0xd0,'scroll_src')
    L('scroll_end');E(0x60)
    L('poll');jsr('scroll');load('view');R(0xd0,'idle');load('count');R(0xf0,'idle');jsr('pico_midi_peaks');check()
    load(BUF+4);I(0xc9,7);R(0xb0,'fatal')
    jsr('palette');jsr('visual');jsr('status');jsr('time_poll')
    load('intent');R(0xf0,'idle')
    load('pending');I(0xc9,1);R(0xf0,'need_select')
    I(0xc9,2);R(0xf0,'need_start')
    I(0xc9,3);R(0xf0,'error_wait')
    load(BUF+4);I(0xc9,6);R(0xf0,'songerr')
    I(0xc9,4);R(0xd0,'idle')
    load(BUF+7);I(0xc9,3);R(0xd0,'idle')
    L('advance_if_possible');load('pos');E(0x18);I(0x69,1);A(0xcd,'count');R(0x90,'auto_next')
    load('loopflag');R(0xd0,'auto_next')
    setb('intent',0);setb('pending',0);jmp('idle')
    L('auto_next');jsr('next_manual');jsr('list');setb('pending',1);jmp('idle')
    L('need_select');load(BUF+7);I(0xc9,2);R(0xf0,'idle')
    load(BUF+4);I(0xc9,1);R(0xf0,'idle');I(0xc9,3);R(0xf0,'idle')
    load('selected');E(0xaa,0xe8,0x8a);jsr('pico_midi_select');check()
    setb('pending',2);jmp('idle')
    L('need_start');load(BUF+4);I(0xc9,6);R(0xf0,'songerr')
    I(0xc9,2);R(0xd0,'idle')
    load(BUF+7);I(0xc9,1);R(0xf0,'start_song');I(0xc9,3);R(0xd0,'idle')
    L('start_song');load('mute10');R(0xf0,'with_drums')
    jsr('pico_midi_play_no_drums');I(0xc9,1);R(0xf0,'play_status')
    # Old firmware rejects AUX=10. Never retry with unmuted drums.
    setb('pending',0);setb('intent',0);jsr('pico_midi_stop')
    txt(2,1,'CH10 MUTE FAILED'.ljust(24));jmp('idle')
    L('with_drums');jsr('pico_midi_play');check()
    L('play_status');load(BUF+4);I(0xc9,3);R(0xf0,'started')
    I(0xc9,4);R(0xf0,'started');jmp('songerr')
    L('started');jsr('read_time');setb('pending',0);setb('bad_run',0);jmp('idle')
    L('songerr');jsr('status');load('skipflag');R(0xf0,'stop_error')
    load(BUF+5);I(0xc9,1);R(0x90,'stop_error');I(0xc9,4);R(0xb0,'stop_error')
    A(0xee,'bad_run')
    # Keep the failing file highlighted and the error visible for five
    # seconds, based on the OS VBI clock, not number of SIO polls.
    # PAL 250 ticks, NTSC 300 ticks; deadline is modulo 65536.
    load(PALNTS);R(0xf0,'ntsc_delay')
    setb('delay_lo',250);setb('delay_hi',0);jmp('set_deadline')
    L('ntsc_delay');setb('delay_lo',44);setb('delay_hi',1)
    L('set_deadline');jsr('clock16');E(0x18);A(0x6d,'delay_lo');store('deadline_lo')
    E(0x8a);A(0x6d,'delay_hi');store('deadline_hi')
    setb('pending',3);txt(11,25,'WAIT 5S      ');jmp('idle')
    L('error_wait');load('skipflag');R(0xf0,'stop_error')
    load(BUF+4);I(0xc9,6);R(0xd0,'stop_error')
    load(BUF+5);I(0xc9,1);R(0x90,'stop_error');I(0xc9,4);R(0xb0,'stop_error')
    jsr('clock16');E(0x38);A(0xed,'deadline_lo');E(0x8a);A(0xed,'deadline_hi')
    I(0x29,0x80);R(0xd0,'idle')
    jsr('clear_wait');load('bad_run');A(0xcd,'count');R(0xb0,'stop_error')
    jmp('advance_if_possible')
    L('stop_error');jsr('clear_wait');setb('intent',0);setb('pending',0)
    L('idle');jsr('frame');jmp('main')
    L('clear_wait');load('pending');I(0xc9,3);R(0xf0,'reset_time');E(0x60)
    # Coherent low/middle RTCLOK snapshot: X high, A low.
    L('clock16');A(0xae,RTC-1);load(RTC);A(0xec,RTC-1);R(0xd0,'clock16');E(0x60)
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
    # Six-row page, selected filename highlighted via ANTIC 2 inverse video.
    L('list');setb('scroll_max',0);jsr('reset_time');load('selected');E(0xaa);A(0xbd,'pages');store('page')
    setb('row',0)
    L('list_row');load('row');E(0xaa);A(0xbd,'rowlo');store('marker_write',1);store('list_write',1)
    A(0xbd,'rowhi');store('marker_write',2);store('list_write',2)
    # list_write starts one column after the marker, no page carry lost.
    A(0xee,'list_write',1);R(0xd0,'dest_ok');A(0xee,'list_write',2)
    L('dest_ok');load('page');E(0x18);A(0x6d,'row');E(0xaa)
    I(0xa9,0);store('hilite');I(0xa9,0);A(0xec,'count');R(0xb0,'marker');A(0xec,'selected');R(0xd0,'marker')
    setb('hilite',128);I(0xa9,ord('>')-32+128)
    L('marker');L('marker_write');A(0x8d,SCREEN)
    A(0xec,'count');R(0xb0,'blankrow')
    A(0xbd,'cachelo');store('list_read',1);A(0xbd,'cachehi');store('list_read',2)
    load('hilite');R(0xf0,'row_ready')
    for k in (1,2):
        load('list_read',k);store('scroll_src',k);store('tail_read',k)
        load('list_write',k);store('scroll_dst',k)
    I(0xa0,31);L('tail_read');A(0xb9,CACHE);R(0xd0,'has_tail')
    E(0x88);I(0xc0,13);R(0xd0,'tail_read');jmp('row_ready')
    L('has_tail');E(0x98,0x38);I(0xe9,13);store('scroll_max')
    setb('offset',0);load(RTC);store('scroll_clock');setb('delay',55)
    L('row_ready');setb('row_valid',1);jmp('copyrow')
    L('blankrow');setb('row_valid',0)
    L('copyrow');I(0xa0,0);L('copychar');load('row_valid');R(0xf0,'blankchar')
    E(0x98);R(0xf0,'gap');E(0x88)
    L('list_read');A(0xb9,CACHE);E(0xc8)
    L('gap');A(0x0d,'hilite');jmp('writechar')
    L('blankchar');I(0xa9,0)
    L('writechar');L('list_write');A(0x99,SCREEN);E(0xc8);I(0xc0,15);R(0xd0,'copychar')
    A(0xee,'row');load('row');I(0xc9,6);R(0x90,'list_row')
    load('selected');E(0x18);I(0x69,1);jsr('decimal');store(SCREEN+11*40+14);E(0x8a);store(SCREEN+11*40+13)
    E(0x60)
    # Keep hardware and OS shadows in agreement. Normal OS attract mode
    # transforms colour shadows, so reset its timer as an active player UI.
    # Explicit hardware writes also cover deferred VBI while SIO is active.
    L('palette');setb(0x4d,0);setb(0x4e,0xfe);setb(0x4f,0)
    setb(0x26f,1);setb(0xd01b,1)
    for player,color in enumerate(PM_COLORS):
        setb(0x2c0+player,color);setb(0xd012+player,color)
    E(0x60)
    # Note-on peaks are interval samples from actual USB MIDI transmission.
    L('visual')
    for ch in range(16):
        load(BUF+4);I(0xc9,3);R(0xd0,'decay'+str(ch))
        load(BUF+9+ch*3);R(0xf0,'decay'+str(ch))
        E(0xaa);A(0xbd,'scale');A(0xcd,'levels',ch);R(0xb0,'level'+str(ch))
        L('decay'+str(ch));load('levels',ch);R(0xf0,'level'+str(ch));E(0x38);I(0xe9,1)
        L('level'+str(ch));store('levels',ch)
    # Three lit scanlines per segment. The fourth stays clear.
    for player in range(4):
        for h in range(1,13):
            # Compare channel heights in X and accumulate the mask in A.
            # All three lines in a cell always hold the same byte.
            cell=PM_PLAYERS+player*256+PM_BOTTOM-h*4
            I(0xa9,0)
            for col,mask in enumerate(PM_MASKS):
                A(0xae,'levels',player*4+col);I(0xe0,h);E(0x90,2);I(0x09,mask)
            A(0xcd,cell);E(0xf0,3*3)
            for y in range(3):store(cell+y)
    E(0x60)
    L('status');setb(SCREEN+451,0);setb(SCREEN+441,0);load(BUF+4);I(0xc9,3);R(0xd0,'no_icon')
    setb(SCREEN+441,layout.PLAY)
    load(BUF+5);I(0x29,128);R(0xf0,'no_icon');setb(SCREEN+451,ord('*')-32)
    L('no_icon');load(BUF+4);I(0xc9,6);R(0xd0,'normal_state')
    load(BUF+5);I(0xc9,5);R(0xb0,'unknown_error');jmp('error_index')
    L('unknown_error');I(0xa9,0)
    L('error_index');E(0x0a,0x0a,0x0a,0xaa)
    for i in range(8):A(0xbd,'errors',i);store(SCREEN+11*40+3+i)
    jmp('status_hex')
    L('normal_state');E(0x0a,0x0a,0x0a,0xaa)
    for i in range(8):A(0xbd,'states',i);store(SCREEN+11*40+3+i)
    txt(11,20,'  ');E(0x60)
    L('status_hex')
    load(BUF+5);jsr('hex');store(SCREEN+11*40+21);E(0x8a);store(SCREEN+11*40+20)
    E(0x60)
    L('fatal');setb(SCREEN+451,0);setb(SCREEN+441,0);txt(11,3,'SIO ERR ');jsr('pico_midi_stop');jmp('wait_exit')
    L('exit');jsr('pico_midi_stop');I(0xc9,1);R(0xf0,'restore');setb(SCREEN+451,0);setb(SCREEN+441,0);txt(11,3,'STOP ERR');jmp('wait_exit')
    L('wait_exit');setb(CH,255);L('wait_key');jsr('frame');load(CH);I(0xc9,28);R(0xd0,'wait_key')
    # META provides ASCII MM:SS fields and a pre-scaled 0..20 fraction.
    # Track requests clear the row before the old player has stopped.
    L('reset_time')
    txt(11,25,'--:-- / --:--')
    setb('clock_failed',0);setb('filled',0);jsr('draw_bar');E(0x60)
    L('time_poll')
    load('intent');R(0xf0,'time_return')
    load('pending');R(0xd0,'time_return')
    load('selected');E(0x18);I(0x69,1);A(0xcd,BUF+6);R(0xd0,'time_return')
    load(BUF+4);I(0xc9,4);R(0xf0,'read_time')
    I(0xc9,3);R(0xd0,'time_return')
    # Sample about twice per second. Unsigned subtraction handles VBI wrap.
    load(RTC);E(0x38);A(0xed,'time_tick');I(0xc9,25);R(0x90,'time_return')
    L('read_time');load('clock_failed');R(0xd0,'time_return')
    load(RTC);store('time_tick')
    jsr('read_metadata');I(0xc9,1);R(0xd0,'time_fault')
    load(META+15);I(0xc9,1);R(0xd0,'time_fault')
    load(META+14);I(0xc9,21);R(0xb0,'time_fault')
    I(0xa2,9);L('validate_time');A(0xbd,META+4)
    A(0xdd,'time_min');R(0x90,'time_fault')
    A(0xdd,'time_limit');R(0xb0,'time_fault')
    E(0xca);a.r(0x10,'validate_time')
    I(0xa2,9);L('write_time');A(0xbd,META+4)
    E(0x38);I(0xe9,32);A(0xbc,'time_col')
    A(0xd9,SCREEN+440);a.r(0xf0,'same_char');A(0x99,SCREEN+440)
    L('same_char');E(0xca);a.r(0x10,'write_time')
    load(META+14);A(0xcd,'filled');R(0xf0,'time_return');store('filled')
    L('draw_bar');A(0xae,'filled')
    for col in range(36):
        A(0xbd,'bar',21*col);store(SCREEN+482+col)
    L('time_return');E(0x60)
    L('time_fault');jsr('reset_time');setb('clock_failed',1);E(0x60)
    L('time_min');E(*b'00:0000:00')
    L('time_limit');E(*b'::;6:::;6:')
    L('time_col');E(25,26,27,28,29,33,34,35,36,37)
    L('bar')
    for col in range(36):
        E(*(layout.FILL+max(0,min(8,i*288//20-col*8)) for i in range(21)))
    L('pages');E(*(i//6*6 for i in range(64)))
    L('scale');E(*(min(12,(i*12+126)//127) for i in range(256)))
    L('filled');E(0);L('time_tick');E(0);L('clock_failed');E(0)
    pico_bus.emit(a,'read_metadata','metadata',META,low=1)
    L('restore');setb(0x22f,0);jsr('frame')
    setb(0xd01d,0) # stop player latches before DOS display returns
    for player in range(4):
        setb(0xd000+player,0);setb(0xd008+player,0);setb(0xd00d+player,0)
    for i,p in enumerate(regs[1:],1):load('saved',i);store(p)
    # Restore the saved colours and priority to GTIA as well as shadows.
    load('saved',10);store(0xd01b)
    for player in range(4):load('saved',11+player);store(0xd012+player)
    load('saved');store(0x22f);setb(CH,255);jsr('frame');E(0x60)
    panel_ui.frame(RTC)
    L('char');I(0xc9,97);R(0x90,'char_range');I(0xc9,123);R(0xb0,'char_range');I(0x29,0xdf)
    L('char_range');I(0xc9,32);R(0x90,'char_blank');I(0xc9,96);R(0xb0,'char_unknown')
    E(0x38);I(0xe9,32);E(0x60)
    L('char_blank');I(0xa9,0);E(0x60)
    L('char_unknown');I(0xa9,ord('?')-32);E(0x60)
    L('decimal');I(0xa2,16);L('dec_loop');I(0xc9,10);R(0x90,'dec_done');E(0x38);I(0xe9,10);E(0xe8);jmp('dec_loop');L('dec_done');E(0x18);I(0x69,16);E(0x60)
    L('hex');store('tmp');E(0x4a,0x4a,0x4a,0x4a,0xaa);A(0xbd,'hexdata');E(0xaa);load('tmp');I(0x29,15);E(0xa8);A(0xb9,'hexdata');E(0x60)
    pico_bus.bind(a,BUF,76,*services)
    pico_bus.emit(a,'pico_midi_directory','directory',BUF,high='dir_op')
    pico_bus.emit(a,'pico_midi_select','select',BUF,high='folder_ok')
    for name in ['folder_ok','view','dir_op','parent','offset','scroll_max','scroll_clock','delay','mute10','wanted','keycode','intent','pending','random','loopflag','selected','pos','count','fetch','i','page','row','hilite','row_valid','tmp','skipflag','bad_run','delay_lo','delay_hi','deadline_lo','deadline_hi']:
        L(name);E(0)
    for name,n in [('saved',len(regs)),('levels',16),('order',64)]:L(name);E(*([0]*n))
    L('hexdata');E(*(ord(c)-32 for c in '0123456789ABCDEF'))
    L('errors')
    for error in ['ERROR','FILE ERR','SIZE ERR','SMF ERR','USB ERR']:E(*(ord(c)-32 for c in error.ljust(8)))
    L('states')
    for state in ['IDLE','LOADING','LOADED','PLAYING','DONE','STOPPED','ERROR']:E(*(ord(c)-32 for c in state.ljust(8)))
    for name,values in [('cachelo',[(CACHE+i*32)&255 for i in range(64)]),
                        ('cachehi',[(CACHE+i*32)>>8 for i in range(64)]),
                        ('rowlo',[(SCREEN+(4+i)*40+23)&255 for i in range(6)]),
                        ('rowhi',[(SCREEN+(4+i)*40+23)>>8 for i in range(6)])]:
        L(name);E(*values)
    code=panel_ui.finish();assert BASE+len(code)<=BUF,hex(BASE+len(code))
    dl,lines,font=layout.assets(SCREEN, DL)
    return b'\xff\xff'+seg(BASE,code) +seg(BUF,bytes(120))+seg(PMBASE,bytes(2048))+seg(SCREEN,bytes(1024))+seg(DL,dl)+seg(layout.LINES,lines)+seg(layout.FONT,font)+seg(CACHE,bytes(2048))+seg(0x2e0,bytes([BASE&255,BASE>>8])),a.labels

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output',type=Path,nargs='?',default=Path('JUKEBOX.COM'));args=p.parse_args()
    data,_=build();args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_bytes(data);print(args.output,len(data))
