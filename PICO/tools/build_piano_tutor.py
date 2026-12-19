#!/usr/bin/env python3
"""PIANOTUT V0.4: native chord tutor for the existing AXIOM MIDI service."""
from pathlib import Path
import argparse
import pico_ui as ui
import pico_bus
from pico_keyboard import WHITE_KEYS, KEY_X, keyboard_bitmap
from asm6502 import ASM,seg

BASE=0x4000; REPLY=0x7000; SEQ=0x7040; FILE=0x7050
SCREEN=0x8000; DL=0x8400; FONT=0x8800; HELD=0x8c00
CH=0x2fc; RTC=0x14
LESSONS=(
    ("C MAJOR",(60,64,67),("C4","E4","G4")),
    ("D MINOR",(62,65,69),("D4","F4","A4")),
    ("E MINOR",(64,67,71),("E4","G4","B4")),
    ("F MAJOR",(65,69,72),("F4","A4","C5")),
    ("G MAJOR",(67,71,74),("G4","B4","D5")),
    ("A MINOR",(69,72,76),("A4","C5","E5")),
)
WHITE=(60,62,64,65,67,69,71,72,74,76)
PITCH_NAMES=('C','C#','D','D#','E','F','F#','G','G#','A','A#','B')
def note_name(n):
    assert 0<=n<128
    return PITCH_NAMES[n%12]+str(n//12-1)
def screen_code(c):
    assert 32<=ord(c)<=95,c
    return ord(c)-32
def lesson_screens():
    """Render an actual five-line treble staff and hollow whole-note heads.
    G4 is the second line from the bottom; C4 has a ledger line.
    Use otherwise unused lowercase glyph positions in this uppercase UI.
    """
    glyphs=[bytes([0x80]*8)];screens=[] # vertical piano-key boundary
    for name,notes,labels in LESSONS:
        s=bytearray(1024)
        def put(row,col,t,inv=False):
            if row in (20,21,22):
                s[row*40+col:row*40+col+len(t)]=ui.options(t)
                return
            assert col+len(t)<=40
            for j,c in enumerate(t):s[row*40+col+j]=(64 if c=='|' else screen_code(c))|(128 if inv else 0)
        s[:40]=ui.title("PIANO TUTOR","0.4")
        put(2,3,name,True);put(2,23,"RH 1-3-5")
        put(3,4,"TREBLE STAFF")
        put(8,0,"G4")
        put(5,22,"NOTES:")
        put(6,22," / ".join(labels))
        put(8,22,"1 THUMB")
        put(9,22,"3 MIDDLE")
        put(10,22,"5 LITTLE")
        # 16 x 7 character cells, line spacing 8 scanlines.
        pix=[[0]*128 for _ in range(56)]
        def dot(x,y):
            if 0<=x<128 and 0<=y<56:pix[y][x]=1
        for y in (8,16,24,32,40):
            for x in range(128):dot(x,y)
        for n in notes:
            y=48-WHITE.index(n)*4
            if n==60:
                for x in range(59,76):dot(x,y)
            # Whole-note hollow oval; clear the staff inside the head.
            for dy,row in enumerate(("01111100","11000110","10000001","01100011","00111110")):
                for dx,v in enumerate(row):pix[y+dy-2][64+dx]=int(v)
        for row in range(7):
            for col in range(16):
                bits=bytes(sum(pix[row*8+y][col*8+x]<<(7-x) for x in range(8)) for y in range(8))
                if not any(bits):continue
                if bits not in glyphs:glyphs.append(bits)
                assert len(glyphs)<=64
                s[(4+row)*40+4+col]=64+glyphs.index(bits)
        # Sample the shared bitmap into four 8x8 character rows. Reuse
        # identical key tiles in the existing RAM font alongside the staff.
        normal=keyboard_bitmap()
        bitmap=bytearray(normal)
        for n in notes:
            for i,v in enumerate(keyboard_bitmap(n)):bitmap[i]^=normal[i]^v
        for col in range(2,38):
            for row in range(4):
                tile=bytes(bitmap[(4+2*(row*8+j))*40+col] for j in range(8))
                if tile not in glyphs:glyphs.append(tile)
                assert len(glyphs)<=64
                s[(12+row)*40+col]=64+glyphs.index(tile)
        for n in WHITE_KEYS:
            col=KEY_X[n]//8
            if n in notes:put(16,col,str((1,3,5)[notes.index(n)]),True)
            elif n%12==0:put(16,col,note_name(n))
        put(17,2,"HELD: "+ "   ".join(n+" -" for n in labels))
        put(18,2,"STATUS: WAITING FOR MIDI")
        put(19,2,"TAKE: EMPTY")
        put(20,2,"- PREV = NEXT T RESET NOTES")
        put(21,2,"R NEW REC P PLAY SPACE STOP")
        put(22,2,"D DEMO   S SAVE /TUTOR   ESC EXIT")
        put(23,2,"RELEASE KEYS BEFORE CHANGING LESSON")
        screens.append(bytes(s))
    return screens,glyphs

def build():
    screens,glyphs=lesson_screens()
    a=ASM(BASE);L=a.label;E=a.e;A=a.a;I=a.i
    branch=0
    def R(op,target):
        nonlocal branch
        branch+=1;skip=f"_b{branch}"
        a.r({0xf0:0xd0,0xd0:0xf0,0x90:0xb0,0xb0:0x90}[op],skip)
        A(0x4c,target);L(skip)
    def setb(p,v):I(0xa9,v);A(0x8d,p)
    def load(p,d=0):A(0xad,p,d)
    def jsr(p):A(0x20,p)
    def jmp(p):A(0x4c,p)
    panel_ui = ui.UI(a, SCREEN)
    text = panel_ui.text
    def msg(name):jsr(name)
    def query(n):I(0xa9,n);jsr("query")
    def seq(n):I(0xa9,n);jsr("seqquery")
    regs=[0x22f,0x230,0x231,0x2f3,0x2f4,0x2c5,0x2c6,0x2c8]
    L("start");E(0xd8)
    for i,p in enumerate(regs):load(p);A(0x8d,"saved",i)
    setb(0x22f,0);jsr("frame")
    I(0xa2,0);L("copyfont")
    for j in range(4):A(0xbd,0xe000+j*256);A(0x9d,FONT+j*256)
    E(0xe8);R(0xd0,"copyfont")
    # Custom symbols are only loaded into RAM, not the ROM font.
    fontpatch=b"".join(glyphs)
    for page in range(0,len(fontpatch),256):
        length=min(256,len(fontpatch)-page)
        I(0xa2,0);L(f"glyphcopy{page}")
        A(0xbd,"glyph_data",page);A(0x9d,FONT+512+page);E(0xe8)
        if length<256:I(0xe0,length)
        R(0xd0,f"glyphcopy{page}")
    for p,v in [(0x230,DL&255),(0x231,DL>>8),(0x2f3,2),(0x2f4,FONT>>8),
                *ui.PALETTE,(0x22f,0x22)]:setb(p,v)
    setb(CH,255);setb("lesson",0);setb("active",0);setb("state",0);setb("lost",0);setb("resync",0);jsr("clear_held")
    jsr("draw");query(0);I(0xc9,1);R(0xd0,"fatal")
    query(2);I(0xc9,1);R(0xd0,"fatal")
    # Snapshot receive error counters before entering the session.
    jsr("snapshot");jmp("poll")
    L("main");load(CH);I(0xc9,255);R(0xf0,"poll")
    E(0x48);setb(CH,255);E(0x68)
    for k,label in [(28,"exit"),*ui.vertical_keys("prev","next"),(45,"reset"),(40,"record"),
                    (10,"play"),(33,"stop"),(62,"save"),(58,"demo")]:
        I(0xc9,k);R(0xf0,label)
    jmp("poll")
    L("next");load("lesson");E(0x18);I(0x69,1);I(0xc9,len(LESSONS));R(0x90,"choose")
    I(0xa9,0);jmp("choose")
    L("prev");load("lesson");R(0xd0,"prevdec");I(0xa9,len(LESSONS))
    L("prevdec");E(0x38);I(0xe9,1)
    L("choose");A(0x8d,"lesson");setb("last_wrong",255);jsr("draw");jmp("poll")
    L("reset");setb("lost",0);jsr("clear_held");setb("resync",1);jmp("poll")
    L("record");load("active");R(0xf0,"poll");load("state");I(0xc9,1);R(0xf0,"poll");I(0xc9,3);R(0xf0,"poll")
    seq(6);I(0xc9,1);R(0xd0,"fatal");jsr("clear_held");jmp("poll")
    # Never replace a recording. Replay a loaded demo with P.
    L("demo");load("active");R(0xf0,"poll");load("state");R(0xd0,"demo_busy")
    jsr("demoquery");I(0xc9,1);R(0xd0,"demo_bad")
    load(FILE+4);R(0xd0,"demo_bad");seq(2);I(0xc9,1);R(0xd0,"fatal")
    text(23,2,"/TUTOR/PTDEMO.MID - P TO REPLAY     ");jsr("clear_held");jmp("poll")
    L("demo_busy");text(23,2,"TAKE IN USE - P REPLAY OR R RECORD  ");jmp("poll")
    L("demo_bad");text(23,2,"CHECK /TUTOR/PTDEMO.MID AND FW 0.6.8");jmp("poll")
    L("play");load("active");R(0xf0,"poll");load("state");I(0xc9,2);R(0xd0,"poll")
    seq(2);I(0xc9,1);R(0xd0,"fatal");jsr("clear_held");jmp("poll")
    L("stop");load("active");R(0xf0,"poll");seq(1);I(0xc9,1);R(0xd0,"fatal");jsr("clear_held");jmp("poll")
    L("save");load("active");R(0xf0,"poll");load("state");I(0xc9,2);R(0xd0,"poll")
    jsr("savequery");I(0xc9,1);R(0xd0,"fatal")
    load(FILE+4);R(0xd0,"savebad")
    text(23,2,"SAVED:                              ")
    I(0xa2,0);L("savename");A(0xbd,FILE+8);I(0xc9,0);R(0xf0,"saveend")
    E(0x38);I(0xe9,32);A(0x9d,SCREEN+23*40+9);E(0xe8);I(0xe0,12);R(0xd0,"savename")
    L("saveend");jsr("clear_held");jmp("poll")
    L("savebad");text(23,2,"SAVE FAILED - CHECK /TUTOR OR FW   ")
    jsr("clear_held");jmp("poll")
    L("poll");query(4);I(0xc9,1);R(0xd0,"fatal")
    load(REPLY+5);I(0x29,5);I(0xc9,1);R(0xd0,"fatal")
    load(REPLY+5);I(0x29,32);R(0xf0,"connecting")
    setb("active",1)
    seq(0);I(0xc9,1);R(0xd0,"fatal")
    load(SEQ+5);I(0x29,127);A(0xcd,"state");R(0xf0,"same_state")
    A(0x8d,"state");jsr("clear_held")
    L("same_state")
    # Refuse scoring after loss/malformed data until explicit release/resync.
    load("resync");R(0xd0,"drain")
    for j in range(8):
        load(REPLY+8+j);A(0xcd,"counters",j);R(0xd0,"lost_data")
    jmp("events")
    L("lost_data");setb("lost",1);jsr("clear_held");jsr("snapshot")
    L("events");load("state");I(0xc9,3);R(0xf0,"feedback")
    load("lost");R(0xd0,"feedback")
    setb("event",0)
    L("event_loop");load("event");A(0xcd,REPLY+6);R(0xb0,"feedback")
    E(0x0a,0x0a,0x0a,0xaa)
    # Channel 1 only; real note-on/off, zero velocity and channel panic.
    A(0xbd,REPLY+21);I(0xc9,0x90);R(0xf0,"note_on")
    I(0xc9,0x80);R(0xf0,"note_off");I(0xc9,0xb0);R(0xd0,"event_next")
    A(0xbd,REPLY+22);I(0xc9,120);R(0xf0,"alloff");I(0xc9,123);R(0xd0,"event_next")
    L("alloff");jsr("clear_held");jmp("event_next")
    L("note_on");A(0xbd,REPLY+23);R(0xf0,"note_off");I(0xa9,1);jmp("store_note")
    L("note_off");I(0xa9,0)
    L("store_note");E(0x48);A(0xbd,REPLY+22);I(0xc9,128);R(0xb0,"invalid_note")
    E(0xaa,0x68);A(0x9d,HELD);R(0xf0,"event_next")
    # Remember a wrong note-on even if its note-off arrives in this batch.
    jsr("is_target");R(0xf0,"remember_wrong")
    setb("last_wrong",255);jmp("event_next")
    L("remember_wrong");A(0x8e,"last_wrong");jmp("event_next")
    L("invalid_note");E(0x68);setb("lost",1);jsr("clear_held");jmp("feedback")
    L("event_next");A(0xee,"event");jmp("event_loop")
    L("drain");jsr("snapshot");jsr("clear_held");load(REPLY+7);R(0xd0,"feedback");setb("resync",0);jmp("feedback")
    L("connecting");setb("active",0);jsr("snapshot");jsr("clear_held")
    jsr("blank_marks");msg("msg_connect");jsr("frame");jmp("main")
    L("feedback");jsr("take_display")
    load("lost");R(0xd0,"feedback_lost")
    load("resync");R(0xd0,"feedback_lost")
    load("state");I(0xc9,3);R(0xf0,"feedback_play")
    I(0xa2,0);setb("count",0)
    L("count_loop");A(0xbd,HELD);R(0xf0,"count_next");A(0xee,"count")
    L("count_next");E(0xe8);I(0xe0,128);R(0xd0,"count_loop")
    setb("matched",0)
    for j in range(3):
        load("lesson");E(0xaa);A(0xbd,f"notes{j}");E(0xaa);A(0xbd,HELD)
        R(0xf0,f"missing{j}");A(0xee,"matched");I(0xa9,screen_code("+")|128);jmp(f"mark{j}")
        L(f"missing{j}");I(0xa9,screen_code("-"))
        L(f"mark{j}");A(0x8d,SCREEN+17*40+11+j*7)
    load("count");A(0xcd,"matched");R(0xd0,"feedback_wrong")
    load("matched");I(0xc9,3);R(0xf0,"feedback_correct")
    load("last_wrong");I(0xc9,255);R(0xd0,"feedback_last")
    msg("msg_wait");jmp("end_poll")
    L("feedback_correct");msg("msg_correct");jmp("end_poll")
    L("feedback_wrong");msg("msg_wrong");setb("shown",0);I(0xa2,0)
    # List up to four wrong held pitches, lowest first, and mark overflow.
    L("wrong_scan");A(0xbd,HELD);R(0xf0,"wrong_next")
    jsr("is_target");R(0xd0,"wrong_next")
    load("shown");I(0xc9,20);R(0xf0,"wrong_more")
    A(0xac,"shown")
    for j in range(4):
        A(0xbd,f"pitch{j}");A(0x99,SCREEN+18*40+17+j)
    load("shown");E(0x18);I(0x69,5);A(0x8d,"shown")
    L("wrong_next");E(0xe8);I(0xe0,128);R(0xd0,"wrong_scan");jmp("end_poll")
    L("wrong_more");setb(SCREEN+18*40+37,screen_code("+"));jmp("end_poll")
    L("feedback_last");msg("msg_last");A(0xae,"last_wrong")
    for j in range(4):
        A(0xbd,f"pitch{j}");A(0x8d,SCREEN+18*40+22+j)
    jmp("end_poll")
    # X is MIDI pitch; preserve X, clobber Y; A=1 for target, 0 otherwise.
    L("is_target");E(0x8a);A(0xac,"lesson")
    for j in range(3):A(0xd9,f"notes{j}");R(0xf0,"is_yes")
    I(0xa9,0);E(0x60)
    L("is_yes");I(0xa9,1);E(0x60)
    L("feedback_lost");jsr("blank_marks");msg("msg_lost");jmp("end_poll")
    L("feedback_play");jsr("blank_marks");msg("msg_play")
    L("end_poll");jsr("frame");jmp("main")
    L("blank_marks")
    for j in range(3):setb(SCREEN+17*40+11+j*7,screen_code("-"))
    E(0x60)
    L("draw")
    for j in range(len(LESSONS)):
        load("lesson");I(0xc9,j);R(0xd0,f"notlesson{j}")
        I(0xa2,0);L(f"copy{j}")
        for page in range(4):
            A(0xbd,f"screen{j}",page*256);A(0x9d,SCREEN+page*256)
        E(0xe8);R(0xd0,f"copy{j}");E(0x60)
        L(f"notlesson{j}")
    E(0x60)
    L("clear_held");setb("last_wrong",255);I(0xa2,0);I(0xa9,0);L("clearloop");A(0x9d,HELD);E(0xe8);I(0xe0,128);R(0xd0,"clearloop");E(0x60)
    L("snapshot")
    for j in range(8):load(REPLY+8+j);A(0x8d,"counters",j)
    E(0x60)
    L("take_display");load("state");E(0xaa)
    for j in range(8):
        A(0xbd,f"take{j}");A(0x8d,SCREEN+19*40+8+j)
    E(0x60)
    for name,t in [("msg_connect","CONNECTING MIDI"),("msg_wait","PLAY THE TARGET NOTES"),
                   ("msg_correct","CORRECT! ALL THREE NOTES"),("msg_wrong","WRONG: "),("msg_last","LAST WRONG: "),
                   ("msg_lost","RELEASE KEYS, T TO RESET"),("msg_play","PLAYING MIDI TAKE")]:
        L(name);I(0xa2,0);L(name+"_copy");A(0xbd,name+"_text");A(0x9d,SCREEN+18*40+10);E(0xe8);I(0xe0,29);R(0xd0,name+"_copy");E(0x60)
        L(name+"_text");E(*(screen_code(c) for c in t.ljust(29)))
    L("fatal");query(2);text(18,2,"MIDI/SIO ERROR - ESC EXIT           ")
    L("fatal_wait");load(CH);I(0xc9,28);R(0xd0,"fatal_wait");jmp("restore")
    L("exit");query(2)
    L("restore");setb(0x22f,0);jsr("frame")
    for i,p in enumerate(regs[1:],1):load("saved",i);A(0x8d,p)
    load("saved");A(0x8d,0x22f);setb(CH,255);jsr("frame");E(0x60)
    panel_ui.frame(RTC)
    pico_bus.emit(a,'query','midi',REPLY)
    pico_bus.emit(a,'seqquery','seq',SEQ,high=1)
    pico_bus.emit(a,'savequery','file',FILE,low=0,high=8)
    pico_bus.emit(a,'demoquery','file',FILE,low=0,high=7)
    for j in range(3):
        L(f"notes{j}");E(*(notes[j] for _,notes,_ in LESSONS))
    for j in range(4):
        L(f"pitch{j}");E(*(screen_code(note_name(n).ljust(4)[j]) for n in range(128)))
    states=("EMPTY","RECORD","READY","PLAYING","FULL","ERROR")
    for j in range(8):
        L(f"take{j}");E(*(screen_code(s.ljust(8)[j]) for s in states))
    for name in ("lesson","active","state","lost","resync","event","count","matched","last_wrong","shown"):
        L(name);E(0)
    L("saved");E(*bytes(len(regs)))
    L("counters");E(*bytes(8))
    L("glyph_data");E(*fontpatch)
    for j,s in enumerate(screens):L(f"screen{j}");E(*s)
    code=panel_ui.finish();assert BASE+len(code)<=REPLY,hex(BASE+len(code))
    dl=ui.display(SCREEN, DL)
    return b"\xff\xff"+seg(BASE,code)+seg(REPLY,bytes(120))+seg(SCREEN,bytes(1024))+seg(DL,dl)+seg(HELD,bytes(128))+seg(0x2e0,bytes([BASE&255,BASE>>8])),a.labels

def demo_midi():
    """Original six chord examples, two beats held and one beat rest, 60 BPM."""
    import struct
    def vlq(n):
        a=[n&127];n>>=7
        while n:a.insert(0,(n&127)|128);n>>=7
        return bytes(a)
    track=bytearray(b"\x00\xff\x51\x03\x0f\x42\x40\x00\xc0\x00")
    for i,(_,notes,_) in enumerate(LESSONS):
        for j,n in enumerate(notes):track+=vlq(96 if i and j==0 else 0)+bytes((0x90,n,80))
        for j,n in enumerate(notes):track+=vlq(192 if j==0 else 0)+bytes((0x80,n,0))
    track+=vlq(96)+b"\xff\x2f\x00"
    return b"MThd"+struct.pack(">IHHH",6,0,1,96)+b"MTrk"+struct.pack(">I",len(track))+track

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("output",type=Path,nargs="?",default=Path("PIANOTUT.XEX"))
    p.add_argument("--demo",type=Path,help="optional original chord demonstration SMF")
    a=p.parse_args();data,_=build();a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_bytes(data);print(a.output,len(data),"bytes")
    if a.demo:a.demo.parent.mkdir(parents=True,exist_ok=True);a.demo.write_bytes(demo_midi());print(a.demo,"six chord examples")
