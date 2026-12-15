#!/usr/bin/env python3
"""SONGTUT V0.3: one-octave beginner melody lessons, existing AXIOM ABI."""
import argparse,struct
from pathlib import Path
from asm6502 import ASM,seg
from build_piano_tutor import note_name,screen_code
BASE=0x4000; REPLY=0x7000; SEQ=0x7040; FILE=0x7050
SCREEN=0x8000; DL=0x8400; HELD=0x8c00; BITMAP=0x9000
WIDTH=320; HEIGHT=96; STRIDE=40
KEY_FIRST=36; KEY_LAST=72 # C2 through C5: exactly 37 keys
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

# One octave of seven white-key positions and five black-key positions.
WHITE_KEYS=tuple(n for n in range(KEY_FIRST,KEY_LAST+1) if n%12 in (0,2,4,5,7,9,11))
BLACK_KEYS=tuple(n for n in range(KEY_FIRST,KEY_LAST+1) if n not in WHITE_KEYS)
KEY_X={n:6+14*i for i,n in enumerate(WHITE_KEYS)}
BLACK_X={n:KEY_X[n+1]-4 for n in BLACK_KEYS}
SMALL={
 "A":("010","101","111","101","101"),"B":("110","101","110","101","110"),
 "C":("111","100","100","100","111"),"D":("110","101","101","101","110"),
 "E":("111","100","110","100","111"),"F":("111","100","110","100","100"),
 "G":("111","100","101","101","111"),"2":("110","001","010","100","111"),
 "3":("110","001","010","001","110"),"4":("101","101","111","001","001"),
 "5":("111","100","110","001","110"),
}
def keyboard_bitmap(target=None):
    """320x96, MSB first. All 37 keys, white-key names and high-contrast cue.
    Draw only actual visible white-key faces; black keys always occlude them.
    """
    p=bytearray(WIDTH*HEIGHT)
    def rect(x,y,w,h,v):
        assert 0<=x<=WIDTH-w and 0<=y<=HEIGHT-h
        for j in range(y,y+h):p[j*WIDTH+x:j*WIDTH+x+w]=bytes([v])*w
    def small(x,y,label):
        for i,c in enumerate(label):
            for j,line in enumerate(SMALL[c]):
                for k,b in enumerate(line):
                    if b=="1":p[(y+j)*WIDTH+x+4*i+k]=1
    for n,x in KEY_X.items():
        rect(x+1,4,13,72,1)
        # bevel at lower edge, black divider, strong light face
        rect(x+2,74,11,1,0)
        small(x+4,78,note_name(n))
        if n==target:
            # dark outlined face, bright inset border and diagonal hatch.
            rect(x+2,5,11,68,0)
            rect(x+3,6,9,66,1)
            for y in range(8,71):
                for xx in range(x+4,x+11):
                    p[y*WIDTH+xx]=int((xx+y)%6<2)
            # Solid upward arrow below label, in the same physical key column.
            for j in range(5):
                rect(x+7-j,85+j,2*j+1,1,1)
            rect(x+5,90,5,5,1)
    for n,x in BLACK_X.items():
        rect(x,4,8,44,0)
        rect(x+1,5,6,42,1)
        rect(x+2,5,4,40,0)
        rect(x+1,47,6,1,0)
    return bytes(sum(p[y*WIDTH+x+i]<<(7-i) for i in range(8))
                 for y in range(HEIGHT) for x in range(0,WIDTH,8))
def keyboard_patches(pitches=None):
    """XOR masks for each teaching key, at most three bytes per scanline."""
    normal=keyboard_bitmap();out=[]
    for n in (PITCH.values() if pitches is None else pitches):
        target=keyboard_bitmap(n)
        diff=bytes(a^b for a,b in zip(normal,target))
        cols=[i for i in range(STRIDE) if any(diff[y*STRIDE+i] for y in range(HEIGHT))]
        assert cols and len(cols)<=3
        start=cols[0];assert cols[-1]-start<3 and start+2<STRIDE
        for c in range(start,start+3):
            out.append((c,bytes(diff[y*STRIDE+c] for y in range(HEIGHT))))
    return out
def demo_timeline():
    """Same beat units/tempo as MIDI. End times in ms, per demo."""
    groups=[s[2] for s in SONGS]+[((notes,beats,chords),) for _,_,notes,beats,chords in PHRASES]
    starts=[];ends=[];notes=[];times=[]
    for group in groups:
        starts.append(len(notes));ticks=0
        for ns,bs,_ in group:
            for n,b in zip(ns,bs):
                notes.append(PITCH[n]);ticks+=96*b
                times.append(ticks*666667//96000)
        ends.append(len(notes))
    assert len(notes)<256 and max(times)<65536
    return starts,ends,notes,times

def build(chord_mode=False):
    # Share the tested ANTIC, XOR renderer, AXIOM transport, auto-advance
    # and CIO cleanup. Only the lesson profile and note matcher differ.
    songs,phrases,starts,pitches=SONGS,PHRASES,STARTS,PITCH
    key_pitches=tuple(PITCH.values())
    timeline=demo_timeline
    if chord_mode:
        from build_chord_tutor import GROUPS,CHORD_PHRASES,CHORD_STARTS,CHORDS,chord_timeline
        songs,phrases,starts=GROUPS,CHORD_PHRASES,CHORD_STARTS
        pitches={str(i):i for i in range(len(CHORDS))}
        key_pitches=tuple(range(48,60))
        key_pitches=tuple(n for n in key_pitches if n in WHITE_KEYS)
        timeline=chord_timeline
    patches=keyboard_patches(key_pitches)
    demo_starts,demo_ends,demo_notes,demo_times=timeline()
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
    regs=[0x22f,0x230,0x231,0x2f3,0x2f4,0x2c5,0x2c6,0x2c8,0x26f]
    L("start");E(0xd8)
    for i,p in enumerate(regs):load(p);A(0x8d,"saved",i)
    setb(0x22f,0);jsr("frame")
    # ANTIC 2 text above/below ANTIC F 320x96 bitmap. Normal GTIA mode.
    for p,v in [(0x230,DL&255),(0x231,DL>>8),(0x2f3,2),(0x2f4,0xe0),
                (0x2c5,0x0e),(0x2c6,0x02),(0x2c8,0x02),(0x26f,0),(0x22f,0x22)]:setb(p,v)
    setb("visible",255);setb("auto_next",1)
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
    for k,label in [(35,"next"),(21,"prev"),(46,"whole_key"),(63,"toggle_auto"),(45,"retry"),(58,"listen_full"),(0,"listen_phrase")]:
        I(0xc9,k);R(0xf0,label)
    jmp("poll")
    L("ignorekey");E(0x68);jmp("poll")
    L("select_song");store("song");setb("whole",0);jmp("first")
    L("toggle_auto");load("auto_next");I(0x49,1);store("auto_next");jsr("show_auto")
    load("auto_next");R(0xf0,"poll");load("lost");R(0xd0,"poll")
    A(0xac,"phrase");load("step");A(0xd9,"lengths");R(0x90,"poll")
    A(0xb9,"last_flags");R(0xd0,"poll");jmp("next")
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
    jsr("show_demo_header");I(0xa9,255);jsr("render_target");jsr("msg_scan")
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
    L("notice_error");setb("notice",2);jsr("show_step");jsr("frame");jmp("main")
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
    if chord_mode:
        L("note_on");A(0xbd,REPLY+23);R(0xf0,"note_off")
        A(0xbd,REPLY+22);I(0xc9,128);R(0xb0,"data_loss");E(0xaa)
        A(0xbd,HELD);R(0xd0,"event_next")
        I(0xa9,1);A(0x9d,HELD);A(0xee,"held_count")
        setb("notice",0)
        load("step");A(0xac,"phrase");A(0xd9,"lengths");R(0xb0,"event_next")
        # X contains incoming pitch. Target ID is set by draw/show_step.
        jsr("is_chord_note");R(0xd0,"chord_on")
        A(0x8e,"last_wrong");setb("good",0);jmp("event_next")
        L("chord_on");jsr("count_matches")
        load("matched");A(0xcd,"held_count");R(0xd0,"bad_chord_on")
        setb("last_wrong",255)
        load("matched");I(0xc9,3);R(0xd0,"bad_chord_on")
        setb("good",1);jmp("event_next")
        L("bad_chord_on");setb("good",0);jmp("event_next")
        L("note_off");A(0xbd,REPLY+22);I(0xc9,128);R(0xb0,"data_loss");E(0xaa)
        A(0xbd,HELD);R(0xf0,"event_next")
        I(0xa9,0);A(0x9d,HELD);A(0xce,"held_count");R(0xd0,"chord_partial_release")
        load("good");R(0xf0,"event_next");setb("good",0);jmp("chord_advance")
        L("chord_partial_release")
        # A wrong extra key can be corrected while keeping the exact triad held.
        load("step");A(0xac,"phrase");A(0xd9,"lengths");R(0xb0,"event_next")
        jsr("count_matches");load("held_count");I(0xc9,3);R(0xd0,"event_next")
        load("matched");I(0xc9,3);R(0xd0,"event_next")
        setb("good",1);setb("last_wrong",255);jmp("event_next")
        L("chord_advance")
    else:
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
    load("whole");A(0x0d,"auto_next");R(0xf0,"event_next");A(0xb9,"last_flags");R(0xd0,"event_next")
    A(0xee,"phrase");setb("step",0);jsr("draw")
    L("event_next");A(0xee,"event");jmp("events")
    L("data_loss");setb("lost",1);jsr("clear_held");jsr("snapshot");jmp("feedback")
    L("drain");jsr("clear_held");jsr("snapshot");load(REPLY+7);R(0xd0,"feedback")
    setb("resync",0);jmp("feedback")
    L("connecting");setb("active",0);setb("demo",0);setb("owned",0);I(0xa9,255);jsr("render_target")
    jsr("clear_held");jsr("snapshot");jsr("msg_connect");jmp("end_poll")
    L("external_active");setb("owned",0);setb("resync",1);I(0xa9,255);jsr("render_target");jsr("msg_external");jmp("end_poll")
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
    L("demo_show");jsr("show_demo_header");jsr("demo_cue");jsr("msg_demo");jmp("end_poll")
    if chord_mode:
        L("feedback");jsr("show_step")
        load("lost");R(0xd0,"feedback_lost");load("resync");R(0xd0,"feedback_lost")
        load("notice");I(0xc9,2);R(0xf0,"end_poll");I(0xc9,1);R(0xf0,"feedback_done")
        A(0xac,"phrase");load("step");A(0xd9,"lengths");R(0xb0,"complete")
        load("last_wrong");I(0xc9,255);R(0xd0,"feedback_wrong")
        load("good");R(0xd0,"feedback_release");jsr("msg_play");jmp("end_poll")
    else:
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
    L("complete");load("whole");A(0x0d,"auto_next");R(0xd0,"song_complete")
    A(0xac,"phrase");A(0xb9,"last_flags");R(0xd0,"song_complete")
    jsr("msg_complete");jmp("end_poll")
    L("song_complete");jsr("msg_songcomplete")
    L("end_poll");jsr("frame");jmp("main")
    L("expected");load("phrase");E(0x0a,0x0a,0x0a,0x18);A(0x6d,"step");E(0xa8)
    A(0xb9,"pitches");store("target");E(0x60)
    if chord_mode:
        L("show_step")
        A(0xac,"phrase");load("step");A(0xd9,"lengths");R(0xb0,"step_done")
        jsr("expected")
        # Row 5 is chord pitches and suggested right-hand fingering.
        for i,(name,notes,fingers) in enumerate(CHORDS):
            load("target");I(0xc9,i);R(0xd0,f"not_tri{i}")
            text(3,16,name.ljust(23))
            text(5,2,(" ".join(note_name(n) for n in notes)+"   RH "+"-".join(map(str,fingers))).ljust(36))
            jmp("tri_draw");L(f"not_tri{i}")
        L("tri_draw");jsr("count_matches")
        load("matched");E(0x18);I(0x69,screen_code("0"));A(0x8d,SCREEN+4*40+8)
        load("target");jsr("render_target");E(0x60)
        L("step_done");text(5,2,"DONE                                ");setb(SCREEN+4*40+8,screen_code("0"))
        I(0xa9,255);jsr("render_target");E(0x60)
        L("is_chord_note");E(0x8a);A(0xac,"target")
        for j in range(3):A(0xd9,f"tri{j}");R(0xf0,"chord_yes")
        I(0xa9,0);E(0x60)
        L("chord_yes");I(0xa9,1);E(0x60)
        L("count_matches");setb("matched",0);A(0xac,"target")
        for j in range(3):
            A(0xb9,f"tri{j}");E(0xaa);A(0xbd,HELD);R(0xf0,f"tri_missing{j}")
            A(0xee,"matched");L(f"tri_missing{j}")
        E(0x60)
    else:
        L("show_step")
        text(5,2,"NEXT:      FINGER:  ")
        A(0xac,"phrase");A(0xb9,"lengths");E(0x18);I(0x69,screen_code("0"));A(0x8d,SCREEN+4*40+10)
        load("step");A(0xd9,"lengths");R(0xb0,"step_done")
        E(0x18);I(0x69,screen_code("1"));A(0x8d,SCREEN+4*40+8)
        jsr("expected");A(0xae,"target")
        for j in range(4):A(0xbd,f"pitch{j}");A(0x8d,SCREEN+5*40+8+j)
        A(0xbd,"fingers");A(0x8d,SCREEN+5*40+21)
        load("target");jsr("render_target");E(0x60)
        L("step_done");A(0xb9,"lengths");E(0x18);I(0x69,screen_code("0"));A(0x8d,SCREEN+4*40+8)
        text(5,2,"DONE               ");I(0xa9,255);jsr("render_target");E(0x60)
    L("draw")
    I(0xa2,0);L("common_copy")
    for j in range(4):A(0xbd,"common",j*256);A(0x9d,SCREEN+j*256)
    E(0xe8);R(0xd0,"common_copy")
    for i,(_,name,_) in enumerate(songs):
        load("song");I(0xc9,i);R(0xd0,f"not_song{i}")
        text(2,2,name);jmp("draw_phrase");L(f"not_song{i}")
    L("draw_phrase");A(0xae,"phrase");A(0xbd,"local_numbers");E(0x18);I(0x69,screen_code("0"));A(0x8d,SCREEN+3*40+(8 if chord_mode else 9))
    A(0xae,"song");A(0xbd,"song_lengths");E(0x18);I(0x69,screen_code("0"));A(0x8d,SCREEN+3*40+(10 if chord_mode else 11))
    load("whole");R(0xf0,"draw_step")
    if not chord_mode:text(3,24,"WHOLE SONG")
    L("draw_step");jsr("show_auto");jsr("show_step");E(0x60)
    L("show_auto");load("auto_next");R(0xf0,"auto_off")
    text(4,24,"A AUTO: ON ");E(0x60)
    L("auto_off");text(4,24,"A AUTO: OFF");E(0x60)
    L("show_demo_header");text(5,2,"LISTENING".ljust(36) if chord_mode else "LISTENING          ")
    if chord_mode:text(3,16,"".ljust(23))
    E(0x60)
    L("demo_cue")
    load("demo");I(0xc9,3);R(0xd0,"demo_no_cue")
    load("listen_no");R(0xf0,"demo_full_index")
    load("phrase");E(0x18);I(0x69,len(songs));E(0xaa);jmp("demo_bounds")
    L("demo_full_index");A(0xae,"song")
    L("demo_bounds");A(0xbd,"demo_ends");store("cue_end");A(0xbd,"demo_starts");E(0xaa)
    L("demo_find");A(0xec,"cue_end");R(0xb0,"demo_no_cue")
    # Compare elapsed MS against note interval end (strictly less).
    load(SEQ+9);A(0xdd,"demo_hi");R(0x90,"demo_found");R(0xd0,"demo_next")
    load(SEQ+8);A(0xdd,"demo_lo");R(0x90,"demo_found")
    L("demo_next");E(0xe8);jmp("demo_find")
    L("demo_found");A(0xbd,"demo_notes")
    if chord_mode:
        E(0x48)
        for i,(name,notes,fingers) in enumerate(CHORDS):
            I(0xc9,i);R(0xd0,f"demo_name_not{i}");text(3,16,name.ljust(23));jmp("demo_name_done");L(f"demo_name_not{i}")
        L("demo_name_done");E(0x68)
    jsr("render_target");E(0x60)
    L("demo_no_cue");I(0xa9,255);jsr("render_target");E(0x60)
    # Restore previous XOR cue, apply new. No per-poll bitmap rebuild.
    L("render_target");A(0xcd,"visible");R(0xf0,"render_done")
    store("new_visible");load("visible");jsr("xor_key")
    load("new_visible");store("visible");jsr("xor_key")
    L("render_done");E(0x60)
    L("xor_key")
    if chord_mode:
        # XOR the same per-key masks in succession. Distinct key faces
        # are disjoint, including when their byte columns overlap.
        for i,(_,notes,_) in enumerate(CHORDS):
            I(0xc9,i);R(0xd0,f"not_chord{i}")
            for n in notes:I(0xa9,key_pitches.index(n)*3);jsr("patch_start")
            E(0x60);L(f"not_chord{i}")
        E(0x60)
    for i,n in enumerate(() if chord_mode else key_pitches):
        I(0xc9,n);R(0xd0,f"not_key{i}");I(0xa9,i*3);jmp("patch_start");L(f"not_key{i}")
    E(0x60)
    L("patch_start");store("patch_index");setb("patch_left",3)
    L("patch_column");A(0xae,"patch_index")
    A(0xbd,"patch_lo");A(0x8d,"mask_read",1)
    A(0xbd,"patch_hi");A(0x8d,"mask_read",2)
    A(0xbd,"patch_cols");A(0x8d,"xor_screen",1);A(0x8d,"write_screen",1)
    setb_addr=lambda name,offset,value:(I(0xa9,value),A(0x8d,name,offset))
    setb_addr("xor_screen",2,BITMAP>>8);setb_addr("write_screen",2,BITMAP>>8)
    I(0xa2,0);L("patch_row")
    L("mask_read");A(0xbd,0)
    L("xor_screen");A(0x4d,BITMAP)
    L("write_screen");A(0x8d,BITMAP)
    E(0x18);A(0xad,"xor_screen",1);I(0x69,STRIDE);A(0x8d,"xor_screen",1);A(0x8d,"write_screen",1)
    R(0x90,"patch_no_carry");A(0xee,"xor_screen",2);A(0xee,"write_screen",2)
    L("patch_no_carry");E(0xe8);I(0xe0,HEIGHT);R(0xd0,"patch_row")
    A(0xee,"patch_index");A(0xce,"patch_left");R(0xd0,"patch_column");E(0x60)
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
    if chord_mode:messages.update(play="PLAY ALL THREE NOTES",release="CORRECT - RELEASE ALL KEYS",complete="CHORD COMPLETE! N NEXT",songcomplete="LESSON COMPLETE! T AGAIN",done="YOUR TURN - PLAY CHORD")
    for name,t in messages.items():
        L("msg_"+name);I(0xa2,0);L("msg_"+name+"_copy")
        A(0xbd,"msg_"+name+"_text");A(0x9d,SCREEN+18*40+10);E(0xe8);I(0xe0,29);R(0xd0,"msg_"+name+"_copy");E(0x60)
        L("msg_"+name+"_text");E(*(screen_code(c) for c in t.ljust(29)))
    L("fatal");query(2);text(18,2,"MIDI/SIO ERROR - ESC EXIT           ")
    L("fatal_wait");load(CH);I(0xc9,28);R(0xd0,"fatal_wait");jmp("restore")
    L("exit");query(2)
    L("restore");setb(0x22f,0);jsr("frame");I(0xa9,255);jsr("render_target")
    # The loaded bitmap can overlap old DOS screen RAM. Restoring SDLST
    # alone is insufficient; rebuild the OS editor via CLOSE/OPEN #0 E:.
    # Leave RAMTOP and other channels alone; use the existing DOS return.
    setb(0x342,12);I(0xa2,0);jsr(0xe456);E(0xd8)
    a.lo(0xa9,"editor_name");A(0x8d,0x344)
    a.lo(0xa9,"editor_name",True);A(0x8d,0x345)
    for p,v in [(0x342,3),(0x34a,12),(0x34b,0),(0x348,0),(0x349,0)]:setb(p,v)
    I(0xa2,0);jsr(0xe456);E(0xd8);A(0x8c,"editor_status")
    E(0x98);I(0x29,128);R(0xd0,"restore_fallback")
    # Clear-screen ATASCII via the freshly opened E: (single-byte PUT).
    for p,v in [(0x342,11),(0x348,0),(0x349,0)]:setb(p,v)
    I(0xa2,0);I(0xa9,0x7d);jsr(0xe456);E(0xd8)
    # Keep the new OS display-list and editor pointers, restore colours only.
    for i in (5,6,7,8):load("saved",i);A(0x8d,regs[i])
    jmp("restore_done")
    L("restore_fallback")
    # If a nonstandard E: handler refuses OPEN, at least restore old shadows.
    for i,p in enumerate(regs[1:],1):load("saved",i);A(0x8d,p)
    load("saved");A(0x8d,0x22f)
    L("restore_done");setb(CH,255);jsr("frame")
    L("exit_return");E(0x60)
    L("editor_name");E(*b"E:\x9b")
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
    L("starts");E(*starts)
    L("song_letters");E(*(ord(s[0]) for s in songs))
    L("local_numbers");E(*(pi+1 for _,pi,*_ in phrases))
    L("last_flags");E(*(int(pi+1==len(songs[si][2])) for si,pi,*_ in phrases))
    L("lengths");E(*(len(n) for _,_,n,_,_ in phrases))
    L("song_lengths");E(*(len(s[2]) for s in songs))
    if chord_mode:
        for j in range(3):
            L(f"tri{j}");E(*(notes[j] for _,notes,_ in CHORDS))
    else:
        L("fingers");E(*(screen_code(str(next((FINGERS[c] for c,p in pitches.items() if p==n),0))) for n in range(128)))
    L("demo_starts");E(*demo_starts);L("demo_ends");E(*demo_ends);L("demo_notes");E(*demo_notes)
    L("demo_lo");E(*(n&255 for n in demo_times));L("demo_hi");E(*(n>>8 for n in demo_times))
    L("pitches");E(*(p for _,_,n,_,_ in phrases for p in ([pitches[c] for c in n]+[0]*(8-len(n)))))
    for j in range(4):
        L(f"pitch{j}");E(*(screen_code(note_name(n).ljust(4)[j]) for n in range(128)))
    for name in ("song","phrase","step","whole","active","state","lost","resync","demo","owned","notice","wait","listen_no","files","truncated","fileindex","event","held_count","good","last_wrong","target","visible","new_visible","patch_index","patch_left","cue_end","auto_next","editor_status","matched"):
        L(name);E(0)
    L("saved");E(*bytes(len(regs)));L("counters");E(*bytes(8))
    L("wanted");E(*(b"CHDA00.MID" if chord_mode else b"TUTM00.MID"))
    for i,(_,mask) in enumerate(patches):L(f"mask{i}");E(*mask)
    L("patch_lo");E(*(a.labels[f"mask{i}"]&255 for i in range(len(patches))))
    L("patch_hi");E(*(a.labels[f"mask{i}"]>>8 for i in range(len(patches))))
    L("patch_cols");E(*(c for c,_ in patches))
    common=bytearray(1024)
    def common_text(row,col,t):
        assert col+len(t)<=40
        for j,c in enumerate(t):common[row*40+col+j]=screen_code(c)
    for row,col,t in [(0,7,"PICO SONG TUTOR V0.3"),(3,2,"PHRASE 0/0"),
        (4,2,"STEP: 0/0"),(5,2,"NEXT:      FINGER:  "),(18,2,"STATUS: "),
        (20,2,"1 MARY  2 ODE  3 TWINKLE"),(21,2,"D SONG DEMO  L PHRASE DEMO"),
        (22,2,"N/B PHRASE  W WHOLE  T RETRY"),(23,2,"A AUTO  SPACE STOP  ESC EXIT")]:common_text(row,col,t)
    if chord_mode:
        common=bytearray(1024)
        for row,col,t in [(0,7,"PICO CHORD TUTOR V0.1"),(3,2,"CHORD 0/0"),
          (4,2,"HELD: 0/3"),(18,2,"STATUS: "),(20,2,"1 MAJOR  2 MINOR  3 PROGRESSION"),
          (21,2,"D SET DEMO  L CHORD DEMO"),(22,2,"N/B CHORD  W ALL  T RETRY"),
          (23,2,"A AUTO  SPACE STOP  ESC EXIT")]:common_text(row,col,t)
    L("common");E(*common)
    code=a.finish();assert BASE+len(code)<=REPLY,hex(BASE+len(code))
    bottom=SCREEN+18*40
    dl=bytes([0x70]*3+[0x42,SCREEN&255,SCREEN>>8]+[2]*5+[0x4f,BITMAP&255,BITMAP>>8]+[0x0f]*(HEIGHT-1)+[0x42,bottom&255,bottom>>8]+[2]*5+[0x41,DL&255,DL>>8])
    assert BITMAP%4096+HEIGHT*STRIDE<=4096 and DL%1024+len(dl)<=1024
    return b"\xff\xff"+seg(BASE,code)+seg(REPLY,bytes(120))+seg(SCREEN,bytes(1024))+seg(DL,dl)+seg(HELD,bytes(128))+seg(BITMAP,keyboard_bitmap())+seg(0x2e0,bytes([BASE&255,BASE>>8])),a.labels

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
