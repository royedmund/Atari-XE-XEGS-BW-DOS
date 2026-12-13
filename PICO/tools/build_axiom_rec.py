#!/usr/bin/env python3
"""Axiom 25 live GM instrument monitor, derived from PIANO.XEX."""
from pathlib import Path
import argparse
from asm6502 import ASM,seg
BASE=0x4000; SCREEN=0x8000; DL=0x8400; REPLY=0x6000; SEQ=0x6040; CH=0x2fc; RTC=0x14

def build():
    a=ASM(BASE); L=a.label; E=a.e; A=a.a; I=a.i; R=a.r
    def setb(p,v): I(0xa9,v);A(0x8d,p)
    def load(p,d=0): A(0xad,p,d)
    def jsr(p): A(0x20,p)
    def jmp(p): A(0x4c,p)
    def text(row,col,s):
        assert col+len(s)<=40
        for i,c in enumerate(s):setb(SCREEN+40*row+col+i,ord(c)-32)
    def hexat(p,row,col):
        load(p);jsr('hexbyte');A(0x8d,SCREEN+row*40+col+1);E(0x8a);A(0x8d,SCREEN+row*40+col)
    def query(aux): I(0xa9,aux);jsr('query')
    regs=[0x22f,0x230,0x231,0x2f3,0x2f4,0x2c5,0x2c6,0x2c8]
    L('start');E(0xd8)
    for i,p in enumerate(regs):load(p);A(0x8d,'saved',i)
    setb(0x22f,0);jsr('frame')
    for p,v in [(0x230,DL&255),(0x231,DL>>8),(0x2f3,2),(0x2f4,0xe0),(0x2c5,0x9e),(0x2c6,0x94),(0x2c8,0x94),(0x22f,0x22)]:setb(p,v)
    I(0xa2,0);I(0xa9,0);L('clear');
    for p in range(0,1024,256):A(0x9d,SCREEN+p)
    E(0xe8);R(0xd0,'clear')
    text(0,2,'MIDI PICO AXIOM / REC V0.2')
    text(1,2,'AXIOM 25 / SC-55 / GM 16 CHANNELS')
    text(3,2,'FLAGS: 00   QUEUE: 00   COUNT: 00')
    text(4,2,'DROPPED: 00000000   BAD: 00000000')
    text(6,2,'TIME (MS HEX)   CIN ST D1 D2 EVENT')
    text(15,2,'FLAGS: 01 INPUT 02 PLAYING 04 FAULT')
    text(16,2,'08 CAPTURE  20 AXIOM ACTIVE')
    text(13,2,'TAKE:          EVENTS: 0000')
    text(14,2,'MS: 00000000  LENGTH: 00000000')
    text(17,2,'RAM TAKE - LOST ON EXIT OR RESET')
    text(19,2,'R REC  P PLAY  SPACE STOP  ESC EXIT')
    text(21,2,'STATUS: CONNECTING...')
    setb(CH,255);query(0);I(0xc9,1);R(0xf0,'found');jmp('fatal')
    L('found');query(2);I(0xc9,1);R(0xf0,'seqcheck');jmp('fatal')
    L('seqcheck');I(0xa9,0);jsr('seqquery');I(0xc9,1);R(0xf0,'loop');jmp('fatal')
    L('loop');load(CH);I(0xc9,255);R(0xf0,'poll');E(0x48);setb(CH,255);E(0x68);I(0xc9,28);R(0xd0,'not_exit');jmp('exit');L('not_exit');I(0xc9,40);R(0xd0,'not_rec');I(0xa9,6);jmp('transport');L('not_rec');I(0xc9,10);R(0xd0,'not_play');I(0xa9,2);jmp('transport');L('not_play');I(0xc9,33);R(0xd0,'poll');I(0xa9,1);L('transport');jsr('seqquery');I(0xc9,1);R(0xf0,'poll');jmp('fatal')
    L('poll');query(4);I(0xc9,1);R(0xf0,'valid');jmp('fatal');L('valid')
    hexat(REPLY+5,3,9);hexat(REPLY+7,3,21);hexat(REPLY+6,3,33)
    for j in range(4):hexat(REPLY+11-j,4,11+2*j);hexat(REPLY+15-j,4,27+2*j)
    load(REPLY+6);R(0xd0,'rows');jmp('idle');L('rows')
    # Update the latest nonempty batch only; old rows are cleared on a shorter batch.
    I(0xa2,0);I(0xa9,0);L('clear_rows');A(0x9d,SCREEN+7*40);E(0xe8);I(0xe0,240);R(0xd0,'clear_rows')
    for i in range(6):
        load(REPLY+6);I(0xc9,i+1);R(0xb0,f'row{i}');jmp('idle');L(f'row{i}')
        for j in range(4):hexat(REPLY+16+8*i+3-j,7+i,2+2*j)
        for j in range(4):hexat(REPLY+20+8*i+j,7+i,18+3*j)
        I(0xa2,8*i);jsr('event_label')
        for j in range(8):
            A(0xbd,'event_names');A(0x8d,SCREEN+40*(7+i)+31+j);E(0xe8)
    L('idle');I(0xa9,0);jsr('seqquery');I(0xc9,1);R(0xf0,'seqvalid');jmp('fatal');L('seqvalid')
    load(SEQ+5);E(0x0a,0x0a,0x0a,0xaa)
    for j in range(8):A(0xbd,'seq_names');A(0x8d,SCREEN+13*40+8+j);E(0xe8)
    hexat(SEQ+7,13,25);hexat(SEQ+6,13,27)
    for j in range(4):hexat(SEQ+11-j,14,6+2*j);hexat(SEQ+15-j,14,24+2*j)
    text(21,2,'STATUS: MMC REC / STOP / PLAY       ');jsr('frame');jmp('loop')
    L('fatal');query(2);text(21,2,'RX PROTOCOL/SIO ERROR - ESC EXIT    ')
    L('fatal_wait');load(CH);I(0xc9,28);R(0xd0,'fatal_wait');jmp('restore')
    L('exit');query(2) # lease expires even if the stop reply is lost
    L('restore');setb(0x22f,0);jsr('frame')
    for i,p in enumerate(regs[1:],1):load('saved',i);A(0x8d,p)
    load('saved');A(0x8d,0x22f);setb(CH,255);jsr('frame');E(0x60)
    L('frame');load(RTC);L('wait');A(0xcd,RTC);R(0xf0,'wait');E(0x60)
    L('query');A(0x8d,0x30a)
    for p,v in [(0x300,0x6d),(0x301,1),(0x302,0x52),(0x303,0x40),(0x304,REPLY&255),(0x305,REPLY>>8),(0x306,2),(0x307,0),(0x308,64),(0x309,0),(0x30b,0)]:setb(p,v)
    jsr(0xe459);E(0xd8);load(0x303);I(0xc9,1);R(0xd0,'bad')
    for i,v in enumerate(b'RXM!\x01'):load(REPLY+i);I(0xc9,v);R(0xd0,'bad')
    load(REPLY+6);I(0xc9,7);R(0xb0,'bad');load(REPLY+7);I(0xc9,129);R(0xb0,'bad');I(0xa9,1);E(0x60)
    L('bad');I(0xa9,0);E(0x60)
    L('seqquery');A(0x8d,0x30a)
    for p,v in [(0x300,0x6d),(0x301,1),(0x302,0x59),(0x303,0x40),(0x304,SEQ&255),(0x305,SEQ>>8),(0x306,2),(0x307,0),(0x308,16),(0x309,0),(0x30b,0)]:setb(p,v)
    jsr(0xe459);E(0xd8);load(0x303);I(0xc9,1);R(0xd0,'seqbad')
    for i,v in enumerate(b'AXS!\x01'):load(SEQ+i);I(0xc9,v);R(0xd0,'seqbad')
    load(SEQ+5);I(0xc9,6);R(0xb0,'seqbad');I(0xa9,1);E(0x60)
    L('seqbad');I(0xa9,0);E(0x60)
    L('seq_names')
    for name in ['EMPTY','RECORD','READY','PLAYING','FULL','ERROR']:E(*(ord(c)-32 for c in name.ljust(8)))
    L('hexbyte');A(0x8d,'tmp');E(0x4a,0x4a,0x4a,0x4a,0xaa);A(0xbd,'hex');E(0xaa);load('tmp');I(0x29,15);E(0xa8);A(0xb9,'hex');E(0x60)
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
    L('hex');E(*(ord(c)-32 for c in '0123456789ABCDEF'));L('tmp');E(0);L('saved');E(*([0]*len(regs)))
    code=a.finish();assert BASE+len(code)<=REPLY
    dl=bytes([0x70]*3+[0x42,SCREEN&255,SCREEN>>8]+[2]*23+[0x41,DL&255,DL>>8])
    return b'\xff\xff'+seg(BASE,code)+seg(REPLY,bytes(80))+seg(SCREEN,bytes(1024))+seg(DL,dl)+seg(0x2e0,bytes([BASE&255,BASE>>8])),a.labels

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output',type=Path,nargs='?',default=Path('AXREC.XEX'));args=p.parse_args();data,_=build();args.output.write_bytes(data);print(args.output,len(data))
