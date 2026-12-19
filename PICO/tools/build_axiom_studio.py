#!/usr/bin/env python3
"""AXIOM Studio V0.4, looping RAM take and SD MIDI browser."""
from pathlib import Path
import argparse
import pico_ui as ui
import pico_panel as style
import pico_bus
from asm6502 import ASM,seg
BASE=0x4000; SCREEN=0x8000; DL=0x8400; REPLY=0x7000; SEQ=0x7040; FILE=0x7050; CH=0x2fc; RTC=0x14

def build():
    a=ASM(BASE); L=a.label; E=a.e; A=a.a; I=a.i
    # Long conditional branches avoid page/browser code-size sensitivity.
    branch_id=0
    def R(op,target):
        nonlocal branch_id
        branch_id+=1;skip=f'_branch{branch_id}'
        a.r({0xf0:0xd0,0xd0:0xf0,0x90:0xb0,0xb0:0x90}[op],skip)
        A(0x4c,target);L(skip)
    def setb(p,v): I(0xa9,v);A(0x8d,p)
    def load(p,d=0): A(0xad,p,d)
    def jsr(p): A(0x20,p)
    def jmp(p): A(0x4c,p)
    panel=style.Panel(a,SCREEN,((1,),range(3,13),range(13,18),(18,19),(21,)))
    def text(row,col,s):
        if row==0:
            name,version=('AXIOM REC','0.2') if 'REC V' in s else ('AXIOM SD FILES' if 'SD MIDI' in s else 'AXIOM STUDIO','0.4')
            panel.text(0,0,ui.title(name,version))
        else:
            panel.text(row,col,ui.options(s) if row in (18,19,20,22,23) or s.startswith(('- PREV','ESC BACK')) else s)
    def hexat(p,row,col):
        load(p);jsr('hexbyte');A(0x8d,SCREEN+row*40+col+1);E(0x8a);A(0x8d,SCREEN+row*40+col)
    def query(aux): I(0xa9,aux);jsr('query')
    regs=[0x22f,0x230,0x231,0x2f3,0x2f4,0x2c5,0x2c6,0x2c8]
    L('start');E(0xd8)
    for i,p in enumerate(regs):load(p);A(0x8d,'saved',i)
    setb(0x22f,0);jsr('frame')
    for p,v in [(0x230,DL&255),(0x231,DL>>8),(0x2f3,2),(0x2f4,style.FONT>>8),*style.PALETTE,(0x22f,0x22)]:setb(p,v)
    jsr('draw_main');jmp('init')
    L('draw_main');I(0xa2,0);I(0xa9,0);L('clear');
    for p in range(0,1024,256):A(0x9d,SCREEN+p)
    E(0xe8);R(0xd0,'clear')
    text(0,2,'MIDI PICO AXIOM STUDIO V0.4')
    text(1,2,'AXIOM 25 / SC-55 / GM 16 CHANNELS')
    text(3,2,'FLAGS: 00   QUEUE: 00   COUNT: 00')
    text(4,2,'DROPPED: 00000000   BAD: 00000000')
    text(6,2,'TIME (MS HEX)   CIN ST D1 D2 EVENT')
    text(15,2,'FLAGS: 01 INPUT 02 PLAYING 04 FAULT')
    text(16,2,'08 CAPTURE  20 AXIOM ACTIVE')
    text(13,2,'TAKE:          EVENTS: 0000')
    text(14,2,'MS: 00000000  LENGTH: 00000000')
    text(17,2,'LOOP: OFF  L TOGGLE / MMC LOOP')
    text(18,2,'O OPEN MIDI   S SAVE MIDI TO SD')
    text(19,2,'R REC  P PLAY  SPACE STOP  ESC EXIT')
    text(21,2,'STATUS: CONNECTING...')
    E(0x60);L('init');setb(CH,255);query(0);I(0xc9,1);R(0xf0,'found');jmp('fatal')
    L('found');query(2);I(0xc9,1);R(0xf0,'seqcheck');jmp('fatal')
    L('seqcheck');I(0xa9,0);jsr('seqquery');I(0xc9,1);R(0xf0,'loop');jmp('fatal')
    L('loop');load(CH);I(0xc9,255);R(0xd0,'key');jmp('poll')
    L('key');E(0x48);setb(CH,255);E(0x68)
    I(0xc9,28);R(0xd0,'not_exit');jmp('exit');L('not_exit')
    for i,(key,cmd) in enumerate([(40,6),(10,2),(33,1),(0,3)]):
        I(0xc9,key);R(0xd0,f'tnext{i}');I(0xa9,cmd);jmp('transport');L(f'tnext{i}')
    I(0xc9,8);R(0xd0,'not_open');I(0xa9,1);jmp('filemenu');L('not_open')
    I(0xc9,62);R(0xd0,'other_key');I(0xa9,3);jmp('filemenu');L('other_key');jmp('poll')
    L('filemenu');jsr('browser');jsr('draw_main');jmp('poll')
    L('transport');jsr('seqquery');I(0xc9,1);R(0xf0,'poll');jmp('fatal')
    L('poll');query(4);I(0xc9,1);R(0xf0,'valid');jmp('fatal');L('valid')
    hexat(REPLY+5,3,9);hexat(REPLY+7,3,21);hexat(REPLY+6,3,33)
    for j in range(4):hexat(REPLY+11-j,4,11+2*j);hexat(REPLY+15-j,4,27+2*j)
    load(REPLY+6);R(0xd0,'rows');jmp('idle');L('rows')
    # Update the latest nonempty batch only; old rows are cleared on a shorter batch.
    I(0xa2,0);I(0xa9,0);L('clear_rows')
    for row in range(7,13):A(0x9d,SCREEN+row*40+1)
    E(0xe8);I(0xe0,38);R(0xd0,'clear_rows')
    for i in range(6):
        load(REPLY+6);I(0xc9,i+1);R(0xb0,f'row{i}');jmp('idle');L(f'row{i}')
        for j in range(4):hexat(REPLY+16+8*i+3-j,7+i,2+2*j)
        for j in range(4):hexat(REPLY+20+8*i+j,7+i,18+3*j)
        I(0xa2,8*i);jsr('event_label')
        for j in range(8):
            A(0xbd,'event_names');A(0x8d,SCREEN+40*(7+i)+31+j);E(0xe8)
    L('idle');I(0xa9,0);jsr('seqquery');I(0xc9,1);R(0xf0,'seqvalid');jmp('fatal');L('seqvalid')
    load(SEQ+5);I(0x29,0x7f);E(0x0a,0x0a,0x0a,0xaa)
    for j in range(8):A(0xbd,'seq_names');A(0x8d,SCREEN+13*40+8+j);E(0xe8)
    hexat(SEQ+7,13,25);hexat(SEQ+6,13,27)
    load(SEQ+5);I(0x29,0x80);R(0xf0,'loopoff');text(17,8,'ON ');jmp('loopshown');L('loopoff');text(17,8,'OFF');L('loopshown')
    for j in range(4):hexat(SEQ+11-j,14,6+2*j);hexat(SEQ+15-j,14,24+2*j)
    text(21,2,'STATUS: MMC REC / STOP / PLAY / LOOP');jsr('frame');jmp('loop')
    L('fatal');query(2);text(21,2,'RX PROTOCOL/SIO ERROR - ESC EXIT    ')
    L('fatal_wait');load(CH);I(0xc9,28);R(0xd0,'fatal_wait');jmp('restore')
    L('exit');query(2) # lease expires even if the stop reply is lost
    L('restore');setb(0x22f,0);jsr('frame')
    for i,p in enumerate(regs[1:],1):load('saved',i);A(0x8d,p)
    load('saved');A(0x8d,0x22f);setb(CH,255);jsr('frame');E(0x60)
    panel.frame(RTC)
    pico_bus.emit(a,'query','midi',REPLY)
    pico_bus.emit(a,'seqquery','seq',SEQ,high=1)
    L('seq_names')
    for name in ['EMPTY','RECORD','READY','PLAYING','FULL','ERROR']:E(*(ord(c)-32 for c in name.ljust(8)))
    # File browser uses Z ($5A) and keeps the live lease through R polling.
    # One page of six numbered entries; Q/W page, N creates a new take,
    # selection requires Y confirmation for both open and overwrite.
    L('browser');A(0x8d,'bmode');setb('page',1);setb('nfiles',0)
    L('brefresh');jsr('bclear');text(0,2,'AXIOM STUDIO / SD MIDI FILES')
    load('bmode');I(0xc9,1);R(0xd0,'bsavemode')
    text(1,2,'OPEN: SELECT 1-6 TO LOAD MIDI');jmp('bmodeok')
    L('bsavemode');text(1,2,'SAVE: 1-6 OVERWRITE / N NEW FILE')
    L('bmodeok');text(11,2,'FIRST: 00  TOTAL: 00  MORE: 00')
    text(13,2,'- PREV PAGE    = NEXT PAGE')
    text(14,2,'ESC BACK TO PERFORMANCE')
    text(16,2,'FILES: /MIDI (FAT SD CARD)')
    I(0xa9,0);I(0xa2,0);jsr('filequery');I(0xc9,1);R(0xf0,'bcheckdir');jmp('bfail')
    L('bcheckdir');load(FILE+4);R(0xf0,'bgotdir');jmp('bstatus')
    L('bgotdir');load(FILE+5);A(0x8d,'nfiles');load(FILE+7);A(0x8d,'bmore')
    setb('page',1)
    L('bpage');hexat('page',11,9);hexat('nfiles',11,20);hexat('bmore',11,30)
    I(0xa2,0);I(0xa9,0);L('brows_clear')
    for row in range(3,9):A(0x9d,SCREEN+row*40+1)
    E(0xe8);I(0xe0,38);R(0xd0,'brows_clear')
    for i in range(6):
        load('page');E(0x18);I(0x69,i);A(0x8d,'bindex')
        A(0xcd,'nfiles');R(0x90,f'bentry{i}');R(0xf0,f'bentry{i}');jmp('bchoose')
        L(f'bentry{i}');load('bindex');I(0xa2,0);jsr('filequery');I(0xc9,1);R(0xf0,f'bvalid{i}');jmp('bfail')
        L(f'bvalid{i}');load(FILE+4);R(0xf0,f'bname{i}');jmp('bstatus')
        L(f'bname{i}');text(3+i,2,str(i+1)+'. ')
        I(0xa2,0);L(f'bchar{i}');A(0xbd,FILE+8);jsr('screenchar');A(0x9d,SCREEN+(3+i)*40+6);E(0xe8);I(0xe0,32);R(0xd0,f'bchar{i}')
    L('bchoose');jsr('browser_key');I(0xc9,28);R(0xd0,'bnotexit');E(0x60)
    L('bnotexit')
    for key,target in ui.vertical_keys('bpageup','bpagedown'):
        I(0xc9,key);R(0xf0,target)
    jmp('bnotnext')
    L('bpageup')
    load('page');I(0xc9,1);R(0xd0,'bprevok');jmp('bchoose');L('bprevok');E(0x38);I(0xe9,6);A(0x8d,'page');jmp('bpage')
    L('bpagedown');load('page');E(0x18);I(0x69,6);A(0xcd,'nfiles');R(0x90,'bnext');R(0xf0,'bnext');jmp('bchoose')
    L('bnext');A(0x8d,'page');jmp('bpage')
    L('bnotnext');I(0xc9,35);R(0xd0,'bnumbers')
    load('bmode');I(0xc9,3);R(0xf0,'bnew');jmp('bchoose')
    L('bnew');I(0xa9,0);I(0xa2,2);jsr('filequery');jmp('bresult')
    L('bnumbers')
    for i,key in enumerate([31,30,26,24,29,27]):
        I(0xc9,key);R(0xd0,f'bkeynext{i}')
        load('page');E(0x18);I(0x69,i);jmp('bselect')
        L(f'bkeynext{i}')
    jmp('bchoose')
    L('bselect');A(0xcd,'nfiles');R(0x90,'bselected');R(0xf0,'bselected');jmp('bchoose')
    L('bselected');A(0x8d,'bindex');I(0xa2,0);jsr('filequery');I(0xc9,1);R(0xf0,'bconfirm_check');jmp('bfail')
    L('bconfirm_check');load(FILE+4);R(0xf0,'bconfirm');jmp('bstatus')
    L('bconfirm');text(18,2,'SELECTED:')
    I(0xa2,0);L('bconfirm_name');A(0xbd,FILE+8);jsr('screenchar');A(0x9d,SCREEN+19*40+2);E(0xe8);I(0xe0,32);R(0xd0,'bconfirm_name')
    text(21,2,'Y CONFIRM REPLACE / N CANCEL')
    L('bask');jsr('browser_key');I(0xc9,28);R(0xd0,'bnotesc');E(0x60)
    L('bnotesc');I(0xc9,35);R(0xd0,'bnotcancel');jmp('brefresh')
    L('bnotcancel');I(0xc9,43);R(0xd0,'bask');load('bindex');E(0x48)
    A(0xae,'bmode');E(0x68);jsr('filequery')
    L('bresult');I(0xc9,1);R(0xf0,'bstatus');jmp('bfail')
    L('bstatus');text(18,2,'FILE STATUS: 00 (00 SUCCESS)')
    hexat(FILE+4,18,15)
    I(0xa2,0);L('bresult_name');A(0xbd,FILE+8);jsr('screenchar');A(0x9d,SCREEN+19*40+2);E(0xe8);I(0xe0,32);R(0xd0,'bresult_name')
    text(21,2,'RETURN REFRESH / ESC BACK      ');jmp('bresultwait')
    L('bfail');text(18,2,'FILE SIO/PROTOCOL ERROR         ')
    text(21,2,'RETURN RETRY / ESC BACK        ')
    L('bresultwait');jsr('browser_key');I(0xc9,28);R(0xd0,'bresultnotesc');E(0x60)
    L('bresultnotesc');I(0xc9,12);R(0xd0,'bresultwait');jmp('brefresh')
    L('bclear');I(0xa2,0);I(0xa9,0);L('bclearing')
    for p in range(0,1024,256):A(0x9d,SCREEN+p)
    E(0xe8);R(0xd0,'bclearing');E(0x60)
    L('screenchar');I(0xc9,32);R(0xb0,'charprint');I(0xa9,32);L('charprint')
    I(0xc9,97);R(0x90,'charcode');I(0xc9,123);R(0xb0,'charunknown');I(0x29,0xdf);jmp('charcode')
    L('charunknown');I(0xa9,63);L('charcode');E(0x38);I(0xe9,32);E(0x60)
    L('browser_key');query(4);I(0xc9,1);R(0xf0,'bkeyok');I(0xa9,28);E(0x60)
    L('bkeyok');jsr('frame');load(CH);I(0xc9,255);R(0xf0,'browser_key');E(0x48);setb(CH,255);E(0x68,0x60)
    pico_bus.emit(a,'filequery','file',FILE,high=None)
    for name in ['bmode','page','nfiles','bmore','bindex']:L(name);E(0)
    panel.hexbyte()
    # Return X = 8-byte label offset; note-on velocity zero is NOTE OFF.
    cc_names=[(1,'MOD'),(7,'VOLUME'),(10,'PAN'),(11,'EXPR'),(64,'SUSTAIN'),(66,'SOSTEN'),(71,'RESON'),(74,'FILTER'),(91,'REVERB'),(93,'CHORUS'),(0,'BANK MSB'),(32,'BANK LSB'),(120,'SOUND OFF'),(123,'NOTES OFF')]
    L('event_label');A(0xbd,REPLY+20);I(0x29,15);I(0xc9,9);R(0xd0,'check_cc')
    A(0xbd,REPLY+23);I(0xc9,0);R(0xd0,'note_on');I(0xa9,8);jmp('name_index')
    L('note_on');I(0xa9,9);jmp('name_index')
    L('check_cc');I(0xc9,11);R(0xf0,'is_cc');jmp('name_index');L('is_cc');A(0xbd,REPLY+22)
    for k,(cc,name) in enumerate(cc_names):
        I(0xc9,cc);R(0xd0,f'ccnext{k}');I(0xa9,16+k);jmp('name_index');L(f'ccnext{k}')
    I(0xa9,11)
    L('name_index');E(0x0a,0x0a,0x0a,0xaa,0x60)
    L('event_names')
    names=['UNKNOWN','UNKNOWN','SYSTEM','SYSTEM','SYSEX','SYSTEM','SYSEX','SYSEX','NOTE OFF','NOTE ON','POLY AT','CC','PROGRAM','CHAN AT','BEND','REALTIME']+[v for _,v in cc_names]
    for name in names:E(*(ord(c)-32 for c in name[:8].ljust(8)))
    L('saved');E(*([0]*len(regs)))
    code=panel.finish();assert BASE+len(code)<=REPLY
    return b'\xff\xff'+seg(BASE,code)+seg(REPLY,bytes(120))+seg(SCREEN,bytes(1024))+panel.segments(DL)+seg(0x2e0,bytes([BASE&255,BASE>>8])),a.labels

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output',type=Path,nargs='?',default=Path('AXSTUDIO.XEX'));args=p.parse_args();data,_=build();args.output.write_bytes(data);print(args.output,len(data))
