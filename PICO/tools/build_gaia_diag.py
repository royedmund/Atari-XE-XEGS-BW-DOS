#!/usr/bin/env python3
"""GAIADIAG: read-only native Atari SH-01 discovery and patch summary."""
import argparse
from pathlib import Path
from asm6502 import ASM,seg
BASE=0x4000; REPLY=0x6000; SCREEN=0x8000; DL=0x8400; CH=0x2fc; RTC=0x14

def build(dump=False):
    a=ASM(BASE);L=a.label;E=a.e;A=a.a;I=a.i;R=a.r
    def sb(p,v):I(0xa9,v);A(0x8d,p)
    def ld(p,d=0):A(0xad,p,d)
    def js(p):A(0x20,p)
    def jmp(p):A(0x4c,p)
    def text(row,col,s):
        assert col+len(s)<=40
        for i,c in enumerate(s):sb(SCREEN+40*row+col+i,ord(c)-32)
    def hx(p,row,col):
        ld(p);js('hexbyte');A(0x8d,SCREEN+row*40+col+1);E(0x8a);A(0x8d,SCREEN+row*40+col)
    def request(op):
        fail='fatal' if op==1 else f'failed{op}'
        I(0xa9,op);js('query');I(0xc9,1);R(0xf0,f'accepted{op}');jmp(fail);L(f'accepted{op}');js('waitreply');I(0xc9,1);R(0xf0,f'complete{op}');jmp(fail);L(f'complete{op}');ld(REPLY+7);I(0xc9,op);R(0xf0,f'opok{op}');jmp(fail);L(f'opok{op}');ld(REPLY+8);I(0xc9,0 if op==1 else 61 if op in (2,7) else 62);R(0xf0,f'lenok{op}');jmp(fail);L(f'lenok{op}')
    def status(row):
        hx(0x303,row,33);text(row,35,'/');hx('state',row,36)
    def finish(op,row):
        status(row);jmp(f'next{op}')
        L(f'failed{op}');status(row);sb('failed',1);text(row,32,'!')
        ld(CH);I(0xc9,28);R(0xd0,f'next{op}');jmp('exit')
        L(f'next{op}')
    regs=[0x22f,0x230,0x231,0x2f3,0x2f4,0x2c5,0x2c6,0x2c8]
    L('start');E(0xd8)
    for i,p in enumerate(regs):ld(p);A(0x8d,'saved',i)
    sb(0x22f,0);js('frame')
    for p,v in [(0x230,DL&255),(0x231,DL>>8),(0x2f3,2),(0x2f4,0xe0),(0x2c5,0x9e),(0x2c6,0x94),(0x2c8,0x94),(0x22f,0x22)]:sb(p,v)
    L('again');I(0xa2,0);I(0xa9,0);L('clear')
    for p in range(0,1024,256):A(0x9d,SCREEN+p)
    E(0xe8);R(0xd0,'clear');sb(CH,255);sb('failed',0)
    if dump:
        text(0,2,'PICO MIDI STUDIO / GAIA DUMP 0.5')
        text(2,2,'READ ONLY   ID: --')
        text(4,2,'BLOCKS: --/19  MSG: --  BAD: --')
        text(5,2,'BYTES: ----  REASON: --')
        text(6,2,'PAGE:COUNT/CHECKSUM (HEX)')
        pages=(0,1,2,3,4,6,8,10,12,*range(13,29))
        for i,page in enumerate(pages):
            row=7+i%9;col=(i//9)*13
            text(row,col,f'{page:02X}:--/--')
        text(17,2,'PATCH: ')
        for t in range(3):text(18+t,2,f'T{t+1} W:-- CUT:-- RES:-- AMP:--')
        text(21,2,'REQUESTING SH-01...')
        text(22,2,'ESC EXIT    RETURN REFRESH')
        request(1);hx(REPLY+6,2,18)
        def dump_request(op):
            I(0xa9,op);js('query');I(0xc9,1);R(0xf0,f'dumpaccepted{op}');jmp('fatal');L(f'dumpaccepted{op}')
            js('waitreply');ld(CH);I(0xc9,28);R(0xd0,f'dumpnotesc{op}');jmp('exit');L(f'dumpnotesc{op}')
            ld(0x303);I(0xc9,1);R(0xf0,f'dumpstatusok{op}');jmp('fatal');L(f'dumpstatusok{op}');ld('state');I(0xc9,3);R(0xf0,f'dumpterminal{op}');I(0xc9,4);R(0xf0,f'dumpterminal{op}');jmp('fatal');L(f'dumpterminal{op}');ld(REPLY+7);I(0xc9,op);R(0xf0,f'dumpopok{op}');jmp('fatal');L(f'dumpopok{op}')
            ld(REPLY+8);I(0xc9,56);R(0xf0,f'dumplenok{op}');jmp('fatal');L(f'dumplenok{op}')
        dump_request(6)
        ld('state');I(0xc9,4);R(0xf0,'checkrepair');jmp('showdump');L('checkrepair');ld(REPLY+13);I(0xc9,1);R(0xf0,'dorepair');jmp('showdump');L('dorepair')
        text(21,2,'REPAIRING MISSING BLOCKS...      ')
        dump_request(11);L('showdump')
        status(2);hx(REPLY+10,4,10);hx(REPLY+11,4,22);hx(REPLY+12,4,31)
        hx(REPLY+15,5,9);hx(REPLY+14,5,11);hx(REPLY+13,5,23)
        ld('state');I(0xc9,3);R(0xf0,'dumpdone');sb('failed',1);L('dumpdone')
        for i in range(25):
            row=7+i%9;col=(i//9)*13
            hx(REPLY+16+i,row,col+3);hx(REPLY+41+i,row,col+6)
        request(7)
        I(0xa2,0);L('name');A(0xbd,REPLY+10);I(0xc9,32);R(0x90,'blank');I(0xc9,127);R(0xb0,'blank');I(0xc9,96);R(0x90,'convert');I(0x29,0xdf);L('convert');E(0x38);I(0xe9,32);jmp('name_store');L('blank');I(0xa9,0);L('name_store');A(0x9d,SCREEN+17*40+9);E(0xe8);I(0xe0,12);R(0xd0,'name');finish(7,17)
        for t in range(3):
            request(8+t)
            for off,col in [(0,7),(0x0c,14),(0x0f,21),(0x15,28)]:hx(REPLY+10+off,18+t,col)
            finish(8+t,18+t)
        ld('failed');R(0xd0,'partial');jmp('allok');L('partial');text(21,2,'PARTIAL DUMP - SEE REASON / S/G    ');jmp('key');L('allok')
        text(21,2,'COMPLETE PATCH CACHED - READ ONLY');jmp('key')
    else:
        text(0,2,'PICO MIDI STUDIO / GAIA DIAG 0.3');text(2,2,'READ ONLY - NO PATCH WRITES')
        text(4,2,'DEVICE ID: --');text(6,2,'PATCH: ');text(8,2,'TONE  WAVE  CUTOFF  RES  LEVEL');text(8,33,'S/G')
        for t in range(3):text(10+t*2,2,f'  {t+1}    --     --     --    --')
        text(18,2,'S/G = SIO/GAIA STATE (HEX). ! ERROR')
        text(20,2,'WAITING FOR SH-01...');text(22,2,'ESC EXIT    RETURN REFRESH')
        request(1);hx(REPLY+6,4,13);status(4)
        request(2);I(0xa2,0);L('name');A(0xbd,REPLY+10);I(0xc9,32);R(0x90,'blank');I(0xc9,127);R(0xb0,'blank');I(0xc9,96);R(0x90,'convert');I(0x29,0xdf);L('convert');E(0x38);I(0xe9,32);jmp('name_store');L('blank');I(0xa9,0);L('name_store');A(0x9d,SCREEN+6*40+9);E(0xe8);I(0xe0,12);R(0xd0,'name');finish(2,6)
        for t in range(3):
            request(3+t)
            for off,col in [(0,9),(0x0c,16),(0x0f,23),(0x15,29)]:hx(REPLY+10+off,10+t*2,col)
            finish(3+t,10+t*2)
        ld('failed');R(0xd0,'partial');jmp('allok');L('partial');text(20,2,'PARTIAL READ - SEE S/G ABOVE    ');jmp('key');L('allok')
        text(20,2,'CONNECTED - READBACK COMPLETE    ');jmp('key')
    L('fatal');text(17,2,'SIO HEX: --   GAIA STATE HEX: --');hx(0x303,17,11);hx('state',17,32);text(20,2,'SIO / GAIA ERROR - RETURN RETRY  ')
    L('key');ld(CH);I(0xc9,28);R(0xf0,'exit');I(0xc9,12);R(0xd0,'key');jmp('again')
    L('exit');sb(0x22f,0);js('frame')
    for i,p in enumerate(regs[1:],1):ld('saved',i);A(0x8d,p)
    ld('saved');A(0x8d,0x22f);sb(CH,255);js('frame');E(0x60)
    L('frame');ld(RTC);L('framewait');A(0xcd,RTC);R(0xf0,'framewait');E(0x60)
    L('waitreply');sb('rounds',4 if dump else 1);sb('tries',240);L('poll');I(0xa9,0);js('query');I(0xc9,1);R(0xd0,'wb');ld(REPLY+5);I(0xc9,3);R(0xf0,'wg');I(0xc9,4);R(0xf0,'wb');ld(CH);I(0xc9,28);R(0xf0,'wb');js('frame');A(0xce,'tries');R(0xd0,'poll');sb('tries',240);A(0xce,'rounds');R(0xd0,'poll');L('wb');I(0xa9,0);E(0x60);L('wg');I(0xa9,1);E(0x60)
    L('query');A(0x8d,0x30a);sb('state',255)
    for p,v in [(0x300,0x6d),(0x301,1),(0x302,0x6c),(0x303,0x40),(0x304,REPLY&255),(0x305,REPLY>>8),(0x306,2),(0x307,0),(0x308,76),(0x309,0),(0x30b,0)]:sb(p,v)
    js(0xe459);E(0xd8);ld(0x303);I(0xc9,1);R(0xd0,'bad')
    for i,v in enumerate(b'GSH!\x01'):ld(REPLY+i);I(0xc9,v);R(0xd0,'bad')
    ld(REPLY+5);A(0x8d,'state');I(0xa9,1);E(0x60);L('bad');I(0xa9,0);E(0x60)
    L('hexbyte');A(0x8d,'tmp');E(0x4a,0x4a,0x4a,0x4a,0xaa);A(0xbd,'hex');E(0xaa);ld('tmp');I(0x29,15);E(0xa8);A(0xb9,'hex');E(0x60)
    L('hex');E(*(ord(c)-32 for c in '0123456789ABCDEF'));L('tmp');E(0);L('state');E(0);L('failed');E(0);L('tries');E(0);L('rounds');E(0);L('saved');E(*([0]*len(regs)))
    code=a.finish();assert BASE+len(code)<=REPLY
    dl=bytes([0x70]*3+[0x42,SCREEN&255,SCREEN>>8]+[2]*23+[0x41,DL&255,DL>>8])
    return b'\xff\xff'+seg(BASE,code)+seg(REPLY,bytes(76))+seg(SCREEN,bytes(1024))+seg(DL,dl)+seg(0x2e0,bytes([BASE&255,BASE>>8]))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output',type=Path,nargs='?',default=Path('GAIADIAG.XEX'));p.add_argument('--dump',action='store_true');args=p.parse_args();data=build(args.dump);args.output.write_bytes(data);print(args.output,len(data),'bytes')
