#!/usr/bin/env python3
"""PIANOTUT V0.2: native chord tutor for the existing AXIOM MIDI service."""
from pathlib import Path
import argparse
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
            assert col+len(t)<=40
            for j,c in enumerate(t):s[row*40+col+j]=(64 if c=='|' else screen_code(c))|(128 if inv else 0)
        put(0,6,"PICO PIANO TUTOR V0.2")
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
        put(12,2,"PIANO: C4 TO E5   INVERSE = TARGET")
        for j,n in enumerate(WHITE):
            col=5+j*3
            put(14,col,"|")
            put(15,col,"|"+labels[notes.index(n)][0] if n in notes else "|"+("CDEFGABCDE"[j]))
            if n in notes:
                put(15,col+1,labels[notes.index(n)][0],True)
                put(16,col+1,str((1,3,5)[notes.index(n)]))
            if j in (0,1,3,4,5,7,8):put(14,col+2,"#")
        put(14,35,"|");put(15,35,"|")
        put(17,2,"HELD: "+ "   ".join(n+" -" for n in labels))
        put(18,2,"STATUS: WAITING FOR MIDI")
        put(19,2,"TAKE: EMPTY")
        put(20,2,"N NEXT B PREV T RESET NOTES")
        put(21,2,"R NEW REC P PLAY SPACE STOP")
        put(22,2,"S SAVE NEW MIDI   ESC EXIT")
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
    def text(row,col,t): 
        assert col+len(t)<=40
        for j,c in enumerate(t):setb(SCREEN+40*row+col+j,screen_code(c))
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
                (0x2c5,0x9e),(0x2c6,0x94),(0x2c8,0x94),(0x22f,0x22)]:setb(p,v)
    setb(CH,255);setb("lesson",0);setb("active",0);setb("state",0);setb("lost",0);setb("resync",0);jsr("clear_held")
    jsr("draw");query(0);I(0xc9,1);R(0xd0,"fatal")
    query(2);I(0xc9,1);R(0xd0,"fatal")
    # Snapshot receive error counters before entering the session.
    jsr("snapshot");jmp("poll")
    L("main");load(CH);I(0xc9,255);R(0xf0,"poll")
    E(0x48);setb(CH,255);E(0x68)
    for k,label in [(28,"exit"),(35,"next"),(21,"prev"),(45,"reset"),(40,"record"),
                    (10,"play"),(33,"stop"),(62,"save")]:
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
    L("savebad");text(23,2,"SAVE FAILED - CHECK SD / AXSTUDIO")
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
                   ("msg_lost","RELEASE KEYS, T TO RESET"),("msg_play","PLAYING YOUR RECORDING")]:
        L(name);I(0xa2,0);L(name+"_copy");A(0xbd,name+"_text");A(0x9d,SCREEN+18*40+10);E(0xe8);I(0xe0,29);R(0xd0,name+"_copy");E(0x60)
        L(name+"_text");E(*(screen_code(c) for c in t.ljust(29)))
    L("fatal");query(2);text(18,2,"MIDI/SIO ERROR - ESC EXIT           ")
    L("fatal_wait");load(CH);I(0xc9,28);R(0xd0,"fatal_wait");jmp("restore")
    L("exit");query(2)
    L("restore");setb(0x22f,0);jsr("frame")
    for i,p in enumerate(regs[1:],1):load("saved",i);A(0x8d,p)
    load("saved");A(0x8d,0x22f);setb(CH,255);jsr("frame");E(0x60)
    L("frame");load(RTC);L("frame_wait");A(0xcd,RTC);R(0xf0,"frame_wait");E(0x60)
    def sio(name,cmd,dst,n,op,magic):
        L(name)
        if name=="savequery":setb(0x30a,0)
        else:A(0x8d,0x30a)
        for p,v in [(0x300,0x6d),(0x301,1),(0x302,cmd),(0x303,0x40),
                    (0x304,dst&255),(0x305,dst>>8),(0x306,32 if cmd==0x5a else 2),
                    (0x307,0),(0x308,n),(0x309,0),(0x30b,op)]:setb(p,v)
        jsr(0xe459);E(0xd8);load(0x303);I(0xc9,1);R(0xd0,"bad")
        for j,v in enumerate(magic):load(dst+j);I(0xc9,v);R(0xd0,"bad")
        if cmd==0x52:
            load(dst+6);I(0xc9,7);R(0xb0,"bad")
            load(dst+7);I(0xc9,129);R(0xb0,"bad")
        if cmd==0x59:load(dst+5);I(0x29,127);I(0xc9,6);R(0xb0,"bad")
        I(0xa9,1);E(0x60)
    sio("query",0x52,REPLY,64,0,b"RXM!\x01")
    sio("seqquery",0x59,SEQ,16,1,b"AXS!\x02")
    sio("savequery",0x5a,FILE,40,2,b"AXF!")
    L("bad");I(0xa9,0);E(0x60)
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
    code=a.finish();assert BASE+len(code)<=REPLY,hex(BASE+len(code))
    dl=bytes([0x70]*3+[0x42,SCREEN&255,SCREEN>>8]+[2]*23+[0x41,DL&255,DL>>8])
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
