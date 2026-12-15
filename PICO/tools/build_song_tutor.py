#!/usr/bin/env python3
"""SONGTUT V0.1: one-octave beginner melody lessons, existing AXIOM ABI."""
import argparse,struct
from pathlib import Path
from asm6502 import ASM,seg
from build_piano_tutor import note_name,screen_code
BASE=0x4000; REPLY=0x7000; SEQ=0x7040; FILE=0x7050
SCREEN=0x8000; DL=0x8400; FONT=0x8800; HELD=0x8c00
CH=0x2fc; RTC=0x14
PITCH=dict(C=48,D=50,E=52,F=53,G=55,A=57)
FINGERS=dict(C=1,D=2,E=3,F=4,G=5,A=5)
# Simplified, public-domain melodies, quarter-note beat units.
SONGS=(
 ("M","MARY HAD A LITTLE LAMB",(
  ("EDCDEEE",(1,1,1,1,1,1,2),"C"),
  ("DDDEGG",(1,1,2,1,1,2),"G / C"),
  ("EDCDEEEE",(1,)*8,"C"),
  ("DDEDC",(1,1,1,1,4),"G / C"))),
 ("O","ODE TO JOY (OPENING THEME)",(
  ("EEFGGFED",(1,)*8,"C / G"),
  ("CCDEEDD",(1,1,1,1,1,1,2),"C / G"),
  ("EEFGGFED",(1,)*8,"C / G"),
  ("CCDEDCC",(1,1,1,1,1,1,2),"C / G / C"))),
 ("T","TWINKLE TWINKLE",(
  ("CCGGAAG",(1,1,1,1,1,1,2),"C / F / C"),
  ("FFEEDDC",(1,1,1,1,1,1,2),"F / C / G / C"),
  ("GGFFEED",(1,1,1,1,1,1,2),"C / F / G"),
  ("GGFFEED",(1,1,1,1,1,1,2),"C / F / G"),
  ("CCGGAAG",(1,1,1,1,1,1,2),"C / F / C"),
  ("FFEEDDC",(1,1,1,1,1,1,2),"F / C / G / C"))),
)
PHRASES=[(si,pi,notes,beats,chords) for si,(_,_,phrases) in enumerate(SONGS)
         for pi,(notes,beats,chords) in enumerate(phrases)]
STARTS=tuple(next(i for i,p in enumerate(PHRASES) if p[0]==si) for si in range(len(SONGS)))
def demo_name(si,phrase=0):return f"TUT{SONGS[si][0]}{phrase:02}.MID"
def midi(phrases):
    # Format 0, 96 PPQN, 90 BPM, note-release gaps. Melody only.
    def vlq(n):
        b=[n&127];n>>=7
        while n:b.insert(0,(n&127)|128);n>>=7
        return bytes(b)
    track=bytearray(b"\x00\xff\x51\x03\x0a\x2c\x2b\x00\xc0\x00")
    gap=0
    for notes,beats,_ in phrases:
        for name,beat in zip(notes,beats):
            n=PITCH[name];ticks=96*beat;hold=ticks-12
            track+=vlq(gap)+bytes((0x90,n,82))
            track+=vlq(hold)+bytes((0x80,n,0));gap=ticks-hold
    track+=vlq(gap)+b"\xff\x2f\x00"
    return b"MThd"+struct.pack(">IHHH",6,0,1,96)+b"MTrk"+struct.pack(">I",len(track))+track
def demo_files():
    out={}
    for si,(_,_,phrases) in enumerate(SONGS):
        out[demo_name(si)]=midi(phrases)
        for pi,p in enumerate(phrases,1):out[demo_name(si,pi)]=midi((p,))
    return out

def phrase_rows():
    """Bass staff (G2 B2 D3 F3 A3), pitch-only heads; durations separately."""
    glyphs=[];rows=[]
    for si,pi,notes,beats,chords in PHRASES:
        assert 0<len(notes)<=8 and len(notes)==len(beats)
        rr=[bytearray(40) for _ in range(6)]
        def put(row,col,t,inv=False):
            assert col+len(t)<=40,(row,col,t)
            for i,c in enumerate(t):rr[row][col+i]=screen_code(c)|(128 if inv else 0)
        put(0,2,SONGS[si][1],True)
        put(1,2,f"PHRASE {pi+1}/{len(SONGS[si][2])}")
        put(2,2,"CHORDS: "+chords)
        put(3,0,"NOTE");put(4,0,"BEAT");put(5,0,"FING")
        for i,(n,b) in enumerate(zip(notes,beats)):
            put(3,6+4*i,n+"3")
            put(4,6+4*i,str(b))
            put(5,6+4*i,str(FINGERS[n]))
        pix=[[0]*128 for _ in range(56)]
        for y in (8,16,24,32,40):pix[y]=[1]*128
        for i,n in enumerate(notes):
            y=28-"CDEFGA".index(n)*4
            x=16*i+4
            for dy,row in enumerate(("01111100","11000110","10000001","01100011","00111110")):
                for dx,v in enumerate(row):pix[y+dy-2][x+dx]=int(v)
        staff=bytearray(112)
        for row in range(7):
            for col in range(16):
                bits=bytes(sum(pix[row*8+y][col*8+x]<<(7-x) for x in range(8)) for y in range(8))
                if not any(bits):continue
                if bits not in glyphs:glyphs.append(bits)
                assert len(glyphs)<=64
                staff[row*16+col]=64+glyphs.index(bits)
        rows.append((b"".join(rr),bytes(staff)))
    return rows,glyphs

def build():
    rows,glyphs=phrase_rows()
    a=ASM(BASE);L=a.label;E=a.e;A=a.a;I=a.i
    branch=0
    def R(op,target):
        nonlocal branch
        branch+=1;skip=f"_b{branch}"
        a.r({0xf0:0xd0,0xd0:0xf0,0x90:0xb0,0xb0:0x90}[op],skip)
        A(0x4c,target);L(skip)
    def setb(p,v):I(0xa9,v);A(0x8d,p)
    def load(p,d=0):A(0xad,p,d)
    def store(p):A(0x8d,p)
    def jsr(p):A(0x20,p)
    def jmp(p):A(0x4c,p)
    def text(row,col,s):
        assert col+len(s)<=40,(row,col,s)
        for j,c in enumerate(s):setb(SCREEN+40*row+col+j,screen_code(c))
    def query(n):I(0xa9,n);jsr("query")
    def seq(n):I(0xa9,n);jsr("seqquery")
    def file(index,op):
        I(0xa9,index);I(0xa2,op);jsr("filequery")
    def success(label="fatal"):
        I(0xc9,1);R(0xd0,label)
    regs=[0x22f,0x230,0x231,0x2f3,0x2f4,0x2c5,0x2c6,0x2c8]
    L("start");E(0xd8)
    for i,p in enumerate(regs):load(p);A(0x8d,"saved",i)
    setb(0x22f,0);jsr("frame")
    I(0xa2,0);L("fontcopy")
    for j in range(4):A(0xbd,0xe000+j*256);A(0x9d,FONT+j*256)
    E(0xe8);R(0xd0,"fontcopy")
    patch=b"".join(glyphs)
    for page in range(0,len(patch),256):
        length=min(256,len(patch)-page)
        I(0xa2,0);L(f"glyphcopy{page}")
        A(0xbd,"glyph_data",page);A(0x9d,FONT+512+page);E(0xe8)
        if length<256:I(0xe0,length)
        R(0xd0,f"glyphcopy{page}")
    for p,v in [(0x230,DL&255),(0x231,DL>>8),(0x2f3,2),(0x2f4,FONT>>8),
                (0x2c5,0x9e),(0x2c6,0x94),(0x2c8,0x94),(0x22f,0x22)]:setb(p,v)
    for name in ("song","phrase","step","whole","active","state","lost","resync","demo","owned","notice"):
        setb(name,0)
    jsr("clear_held");setb(CH,255);jsr("draw")
    query(0);success();query(2);success();jsr("snapshot");jmp("poll")
    L("main");load(CH);I(0xc9,255);R(0xf0,"poll")
    E(0x48);setb(CH,255);E(0x68)
    I(0xc9,28);R(0xf0,"exit")
    I(0xc9,33);R(0xf0,"stop")
    E(0x48);load("demo");R(0xd0,"ignorekey")
    load("state");I(0xc9,3);R(0xf0,"ignorekey")
    I(0xc9,1);R(0xf0,"ignorekey");E(0x68)
    for i,k in enumerate((31,30,26)):
        I(0xc9,k);R(0xd0,f"songkey{i}");I(0xa9,i);jmp("select_song");L(f"songkey{i}")
    for k,label in [(35,"next"),(21,"prev"),(46,"whole_key"),(45,"retry"),(58,"listen_full"),(0,"listen_phrase")]:
        I(0xc9,k);R(0xf0,label)
    jmp("poll")
    L("ignorekey");E(0x68);jmp("poll")
    L("select_song");store("song");setb("whole",0);jmp("first")
    L("whole_key");setb("whole",1)
    L("first");A(0xae,"song");A(0xbd,"starts");store("phrase");jmp("new_phrase")
    L("next");setb("whole",0);A(0xae,"phrase");A(0xbd,"last_flags");R(0xd0,"new_phrase")
    A(0xee,"phrase");jmp("new_phrase")
    L("prev");setb("whole",0);A(0xae,"phrase");A(0xbd,"local_numbers");I(0xc9,1);R(0xf0,"new_phrase")
    A(0xce,"phrase")
    L("new_phrase");setb("step",0);setb("notice",0);jsr("clear_held");setb("resync",1);jsr("draw");jmp("poll")
    L("retry");setb("lost",0);load("whole");R(0xd0,"first");jmp("new_phrase")
    L("listen_full");I(0xa9,0);jmp("listen")
    L("listen_phrase");A(0xae,"phrase");A(0xbd,"local_numbers")
    L("listen");store("listen_no")
    load("active");R(0xf0,"poll")
    # Only overwrite our own demo take, never an unexpected external take.
    load("state");R(0xf0,"listen_ok");I(0xc9,2);R(0xd0,"external_take")
    load("owned");R(0xf0,"external_take")
    L("listen_ok");load(SEQ+5);I(0x29,128);R(0xd0,"external_take")
    jsr("clear_held");setb("resync",1);setb("notice",0)
    A(0xae,"song");A(0xbd,"song_letters");A(0x8d,"wanted",3)
    load("listen_no");E(0x18);I(0x69,48);A(0x8d,"wanted",5)
    jsr("show_filename");jsr("msg_scan")
    file(0,0);success();load(FILE+4);R(0xd0,"file_error")
    load(FILE+5);I(0xc9,65);R(0xb0,"file_error");store("files")
    load(FILE+7);store("truncated");setb("fileindex",1)
    L("find_loop");load("files");A(0xcd,"fileindex");R(0x90,"not_found")
    query(4);success();load(REPLY+5);I(0x29,37);I(0xc9,33);R(0xd0,"fatal")
    load(CH);I(0xc9,28);R(0xf0,"exit");I(0xc9,33);R(0xf0,"cancel_scan")
    load("fileindex");I(0xa2,0);jsr("filequery");success()
    load(FILE+4);R(0xd0,"file_error");load(FILE+18);R(0xd0,"next_file")
    I(0xa2,0);L("compare_name");A(0xbd,FILE+8)
    I(0xc9,97);R(0x90,"cmp_char");I(0xc9,123);R(0xb0,"cmp_char");I(0x29,0xdf)
    L("cmp_char");A(0xdd,"wanted");R(0xd0,"next_file")
    E(0xe8);I(0xe0,10);R(0xd0,"compare_name")
    load("fileindex");I(0xa2,1);jsr("filequery");success()
    load(FILE+4);R(0xd0,"file_error")
    setb("owned",1);setb("demo",1);setb("wait",60);jmp("poll")
    L("next_file");A(0xee,"fileindex");jmp("find_loop")
    L("not_found");load("truncated");R(0xd0,"truncated_error")
    jsr("msg_missing");jmp("notice_error")
    L("truncated_error");jsr("msg_truncated");jmp("notice_error")
    L("file_error");jsr("msg_fileerror");jmp("notice_error")
    L("external_take");jsr("msg_external")
    L("notice_error");setb("notice",2);jsr("frame");jmp("main")
    L("cancel_scan");setb(CH,255);jmp("stop")
    L("stop");load("active");R(0xf0,"poll")
    seq(1);success();setb("demo",0);setb("notice",0)
    jsr("clear_held");setb("resync",1);jmp("poll")
    L("poll");query(4);success()
    load(REPLY+5);I(0x29,5);I(0xc9,1);R(0xd0,"fatal")
    load(REPLY+5);I(0x29,32);R(0xf0,"connecting")
    setb("active",1);seq(0);success()
    load(SEQ+5);I(0x29,127);store("state")
    load("demo");R(0xd0,"demo_poll")
    load("state");I(0xc9,1);R(0xf0,"external_active");I(0xc9,3);R(0xf0,"external_active")
    load("resync");R(0xd0,"drain")
    for j in range(8):
        load(REPLY+8+j);A(0xcd,"counters",j);R(0xd0,"data_loss")
    load("lost");R(0xd0,"feedback");setb("event",0)
    L("events");load("event");A(0xcd,REPLY+6);R(0xb0,"feedback")
    E(0x0a,0x0a,0x0a,0xaa)
    A(0xbd,REPLY+21);I(0xc9,0x90);R(0xf0,"note_on")
    I(0xc9,0x80);R(0xf0,"note_off");I(0xc9,0xb0);R(0xd0,"event_next")
    A(0xbd,REPLY+22);I(0xc9,120);R(0xf0,"all_off");I(0xc9,123);R(0xd0,"event_next")
    L("all_off");jsr("clear_held");jmp("event_next")
    L("note_on");A(0xbd,REPLY+23);R(0xf0,"note_off")
    A(0xbd,REPLY+22);I(0xc9,128);R(0xb0,"data_loss");E(0xaa)
    A(0xbd,HELD);R(0xd0,"event_next")
    I(0xa9,1);A(0x9d,HELD);A(0xee,"held_count")
    setb("notice",0);load("held_count");I(0xc9,1);R(0xd0,"wrong")
    load("step");A(0xac,"phrase");A(0xd9,"lengths");R(0xb0,"event_next")
    jsr("expected");A(0xec,"target");R(0xd0,"wrong")
    setb("good",1);setb("last_wrong",255);jmp("event_next")
    L("wrong");setb("good",0);A(0x8e,"last_wrong");jmp("event_next")
    L("note_off");A(0xbd,REPLY+22);I(0xc9,128);R(0xb0,"data_loss");E(0xaa)
    A(0xbd,HELD);R(0xf0,"event_next")
    I(0xa9,0);A(0x9d,HELD);A(0xce,"held_count");R(0xd0,"event_next")
    load("good");R(0xf0,"event_next");setb("good",0)
    A(0xee,"step");A(0xac,"phrase");load("step");A(0xd9,"lengths");R(0x90,"event_next")
    load("whole");R(0xf0,"event_next");A(0xb9,"last_flags");R(0xd0,"event_next")
    A(0xee,"phrase");setb("step",0);jsr("draw")
    L("event_next");A(0xee,"event");jmp("events")
    L("data_loss");setb("lost",1);jsr("clear_held");jsr("snapshot");jmp("feedback")
    L("drain");jsr("clear_held");jsr("snapshot");load(REPLY+7);R(0xd0,"feedback")
    setb("resync",0);jmp("feedback")
    L("connecting");setb("active",0);setb("demo",0);setb("owned",0)
    jsr("clear_held");jsr("snapshot");jsr("msg_connect");jmp("end_poll")
    L("external_active");setb("owned",0);setb("resync",1);jsr("msg_external");jmp("end_poll")
    L("demo_poll");jsr("clear_held");jsr("snapshot");setb("resync",1)
    load(SEQ+5);I(0x29,128);R(0xd0,"demo_abort")
    load("demo");I(0xc9,1);R(0xf0,"demo_ready");I(0xc9,2);R(0xf0,"demo_start")
    load("state");I(0xc9,3);R(0xf0,"demo_show")
    I(0xc9,2);R(0xd0,"demo_abort")
    setb("demo",0);setb("notice",1);jsr("msg_done");jmp("end_poll")
    L("demo_ready");load("state");I(0xc9,2);R(0xd0,"demo_wait")
    seq(2);success();setb("demo",2);setb("wait",60);jmp("demo_show")
    L("demo_start");load("state");I(0xc9,3);R(0xd0,"demo_wait")
    setb("demo",3);jmp("demo_show")
    L("demo_wait");A(0xce,"wait");R(0xd0,"demo_show")
    L("demo_abort");seq(1);success();setb("demo",0);setb("notice",2);jsr("msg_fileerror");jmp("end_poll")
    L("demo_show");jsr("msg_demo");jmp("end_poll")
    L("feedback");jsr("show_step")
    load("lost");R(0xd0,"feedback_lost");load("resync");R(0xd0,"feedback_lost")
    load("notice");I(0xc9,2);R(0xf0,"end_poll");I(0xc9,1);R(0xf0,"feedback_done")
    A(0xac,"phrase");load("step");A(0xd9,"lengths");R(0xb0,"complete")
    load("last_wrong");I(0xc9,255);R(0xd0,"feedback_wrong")
    load("good");R(0xd0,"feedback_release");jsr("msg_play");jmp("end_poll")
    L("feedback_release");jsr("msg_release");jmp("end_poll")
    L("feedback_wrong");jsr("msg_wrong");A(0xae,"last_wrong")
    for j in range(4):A(0xbd,f"pitch{j}");A(0x8d,SCREEN+18*40+17+j)
    jmp("end_poll")
    L("feedback_lost");jsr("msg_lost");jmp("end_poll")
    L("feedback_done");jsr("msg_done");jmp("end_poll")
    L("complete");load("whole");R(0xd0,"song_complete")
    jsr("msg_complete");jmp("end_poll")
    L("song_complete");jsr("msg_songcomplete")
    L("end_poll");jsr("frame");jmp("main")
    L("expected");load("phrase");E(0x0a,0x0a,0x0a,0x18);A(0x6d,"step");E(0xa8)
    A(0xb9,"pitches");store("target");E(0x60)
    L("show_step")
    I(0xa2,0);L("unmark");A(0xbd,SCREEN+5*40+6);I(0x29,127);A(0x9d,SCREEN+5*40+6);E(0xe8);I(0xe0,32);R(0xd0,"unmark")
    for i,n in enumerate("CDEFGA"):setb(SCREEN+16*40+6+i*4,screen_code(n))
    A(0xac,"phrase");A(0xb9,"lengths");E(0x18);I(0x69,screen_code("0"));A(0x8d,SCREEN+17*40+10)
    load("step");A(0xd9,"lengths");R(0xb0,"step_done")
    E(0x18);I(0x69,screen_code("1"));A(0x8d,SCREEN+17*40+8)
    jsr("expected");A(0xae,"target")
    for j in range(4):A(0xbd,f"pitch{j}");A(0x8d,SCREEN+17*40+20+j)
    load("step");E(0x0a,0x0a,0xaa)
    for j in range(2):A(0xbd,SCREEN+5*40+6+j);I(0x09,128);A(0x9d,SCREEN+5*40+6+j)
    for i,n in enumerate("CDEFGA"):
        load("target");I(0xc9,PITCH[n]);R(0xd0,f"key_not{i}")
        setb(SCREEN+16*40+6+i*4,screen_code(n)|128)
        L(f"key_not{i}")
    E(0x60)
    L("step_done");A(0xb9,"lengths");E(0x18);I(0x69,screen_code("0"));A(0x8d,SCREEN+17*40+8)
    text(17,20,"DONE");E(0x60)
    L("draw")
    # Common static screen copied four pages, compact per-phrase rows/staff.
    I(0xa2,0);L("common_copy")
    for j in range(4):A(0xbd,"common",j*256);A(0x9d,SCREEN+j*256)
    E(0xe8);R(0xd0,"common_copy")
    for i,(chars,staff) in enumerate(rows):
        load("phrase");I(0xc9,i);R(0xd0,f"notphrase{i}")
        I(0xa2,0);L(f"copyrows{i}")
        for j in range(6):A(0xbd,f"rows{i}",j*40);A(0x9d,SCREEN+(2+j)*40)
        E(0xe8);I(0xe0,40);R(0xd0,f"copyrows{i}")
        I(0xa2,0);L(f"copystaff{i}")
        for j in range(7):A(0xbd,f"staff{i}",j*16);A(0x9d,SCREEN+(9+j)*40+3)
        E(0xe8);I(0xe0,16);R(0xd0,f"copystaff{i}")
        jmp("draw_mode");L(f"notphrase{i}")
    L("draw_mode");load("whole");R(0xf0,"draw_step")
    text(3,24,"WHOLE SONG")
    L("draw_step");jsr("show_step");E(0x60)
    L("show_filename");text(19,2,"DEMO: ")
    I(0xa2,0);L("filename_loop");A(0xbd,"wanted");E(0x38);I(0xe9,32);A(0x9d,SCREEN+19*40+8);E(0xe8);I(0xe0,10);R(0xd0,"filename_loop");E(0x60)
    L("clear_held");setb("last_wrong",255);setb("held_count",0);setb("good",0)
    I(0xa2,0);I(0xa9,0);L("clearloop");A(0x9d,HELD);E(0xe8);I(0xe0,128);R(0xd0,"clearloop");E(0x60)
    L("snapshot")
    for j in range(8):load(REPLY+8+j);A(0x8d,"counters",j)
    E(0x60)
    messages={"connect":"CONNECTING MIDI","play":"PLAY HIGHLIGHTED NOTE","release":"CORRECT - RELEASE KEY",
              "wrong":"WRONG: ","lost":"RELEASE KEYS, T TO RESET","scan":"FINDING DEMO ON SD",
              "missing":"DEMO NOT FOUND IN /MIDI","truncated":"DEMO NOT IN FIRST 64 FILES",
              "fileerror":"DEMO FILE / PLAY ERROR","external":"STOP OTHER TAKE / LOOP",
              "demo":"LISTENING... SPACE STOPS","done":"YOUR TURN - PLAY THE NOTE",
              "complete":"PHRASE COMPLETE! N NEXT","songcomplete":"SONG COMPLETE! T AGAIN"}
    for name,t in messages.items():
        L("msg_"+name);I(0xa2,0);L("msg_"+name+"_copy")
        A(0xbd,"msg_"+name+"_text");A(0x9d,SCREEN+18*40+10);E(0xe8);I(0xe0,29);R(0xd0,"msg_"+name+"_copy");E(0x60)
        L("msg_"+name+"_text");E(*(screen_code(c) for c in t.ljust(29)))
    L("fatal");query(2);text(18,2,"MIDI/SIO ERROR - ESC EXIT           ")
    L("fatal_wait");load(CH);I(0xc9,28);R(0xd0,"fatal_wait");jmp("restore")
    L("exit");query(2)
    L("restore");setb(0x22f,0);jsr("frame")
    for i,p in enumerate(regs[1:],1):load("saved",i);A(0x8d,p)
    load("saved");A(0x8d,0x22f);setb(CH,255);jsr("frame");E(0x60)
    L("frame");load(RTC);L("frame_wait");A(0xcd,RTC);R(0xf0,"frame_wait");E(0x60)
    def sio(name,cmd,dst,n,op,magic):
        L(name);A(0x8d,0x30a)
        if op is None:A(0x8e,0x30b)
        else:setb(0x30b,op)
        for p,v in [(0x300,0x6d),(0x301,1),(0x302,cmd),(0x303,0x40),
                    (0x304,dst&255),(0x305,dst>>8),(0x306,32 if cmd==0x5a else 2),
                    (0x307,0),(0x308,n),(0x309,0)]:setb(p,v)
        jsr(0xe459);E(0xd8);load(0x303);I(0xc9,1);R(0xd0,"bad")
        for j,v in enumerate(magic):load(dst+j);I(0xc9,v);R(0xd0,"bad")
        if cmd==0x52:
            load(dst+6);I(0xc9,7);R(0xb0,"bad")
            load(dst+7);I(0xc9,129);R(0xb0,"bad")
        if cmd==0x59:load(dst+5);I(0x29,127);I(0xc9,6);R(0xb0,"bad")
        I(0xa9,1);E(0x60)
    sio("query",0x52,REPLY,64,0,b"RXM!\x01")
    sio("seqquery",0x59,SEQ,16,1,b"AXS!\x02")
    sio("filequery",0x5a,FILE,40,None,b"AXF!")
    L("bad");I(0xa9,0);E(0x60)
    L("starts");E(*STARTS)
    L("song_letters");E(*(ord(s[0]) for s in SONGS))
    L("local_numbers");E(*(pi+1 for _,pi,*_ in PHRASES))
    L("last_flags");E(*(int(pi+1==len(SONGS[si][2])) for si,pi,*_ in PHRASES))
    L("lengths");E(*(len(n) for _,_,n,_,_ in PHRASES))
    L("pitches");E(*(p for _,_,n,_,_ in PHRASES for p in ([PITCH[c] for c in n]+[0]*(8-len(n)))))
    for j in range(4):
        L(f"pitch{j}");E(*(screen_code(note_name(n).ljust(4)[j]) for n in range(128)))
    for name in ("song","phrase","step","whole","active","state","lost","resync","demo","owned","notice","wait","listen_no","files","truncated","fileindex","event","held_count","good","last_wrong","target"):
        L(name);E(0)
    L("saved");E(*bytes(len(regs)));L("counters");E(*bytes(8))
    L("wanted");E(*b"TUTM00.MID")
    L("glyph_data");E(*patch)
    common=bytearray(1024)
    def common_text(row,col,t):
        assert col+len(t)<=40
        for j,c in enumerate(t):common[row*40+col+j]=screen_code(c)
    for row,col,t in [(0,7,"PICO SONG TUTOR V0.1"),(8,0,"BASS STAFF - PITCH GUIDE"),
        (10,23,"RIGHT HAND"),(11,23,"1 THUMB  2 INDEX"),(12,23,"3 MIDDLE"),(13,23,"4 RING  5 LITTLE"),
        (15,2,"C3=48  A3=57  SHIFT FOR A"),
        (16,0,"KEY:  C   D   E   F   G   A"),
        (17,2,"STEP: 0/0   NEXT: "),(18,2,"STATUS: "),
        (20,2,"1 MARY  2 ODE  3 TWINKLE"),(21,2,"D FULL DEMO  L PHRASE DEMO"),
        (22,2,"N/B PHRASE  W WHOLE  T RETRY"),(23,2,"SPACE STOP  ESC EXIT")]:common_text(row,col,t)
    L("common");E(*common)
    for i,(chars,staff) in enumerate(rows):
        L(f"rows{i}");E(*chars);L(f"staff{i}");E(*staff)
    code=a.finish();assert BASE+len(code)<=REPLY,hex(BASE+len(code))
    dl=bytes([0x70]*3+[0x42,SCREEN&255,SCREEN>>8]+[2]*23+[0x41,DL&255,DL>>8])
    return b"\xff\xff"+seg(BASE,code)+seg(REPLY,bytes(120))+seg(SCREEN,bytes(1024))+seg(DL,dl)+seg(HELD,bytes(128))+seg(0x2e0,bytes([BASE&255,BASE>>8])),a.labels

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path,nargs="?",default=Path("SONGTUT.XEX"))
    p.add_argument("--demos",type=Path,help="write lesson MIDI files to this local folder")
    args=p.parse_args();data,_=build();args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_bytes(data)
    print(args.output,len(data),"bytes")
    if args.demos:
        args.demos.mkdir(parents=True,exist_ok=True)
        for name,data in demo_files().items():(args.demos/name).write_bytes(data)
        print(len(demo_files()),"demonstration MIDI files",args.demos)
