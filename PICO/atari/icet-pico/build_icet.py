"""Ice-T PICO 0.4: reproducible original 48K build and native SIO derivative.
Original Ice-T by Itay Chamiel, GPL-3.0; see upstream LICENSE.
No Atari 850 loader is used. All changes are applied to a disposable copy.
"""
import argparse
import hashlib
from pathlib import Path
import shutil
import struct
import subprocess

UPSTREAM="https://github.com/itaych/Ice-T.git"
REV="b78f7e9e188ed0ea1202dec9d38218e2714808fa"
FONT="7c29cd15f8b4b3812399ed2bca9da6acce5d49b4"
HERE=Path(__file__).resolve().parent

def run(*args,cwd=None):
    subprocess.run([str(a) for a in args],cwd=cwd,check=True)
def git(path,*args):
    return subprocess.check_output(["git","-C",str(path),*args],text=True).strip()
def one(s,a,b):
    if s.count(a)!=1:raise ValueError("unexpected upstream anchor: "+repr(a))
    return s.replace(a,b,1)
def span(s,a,b,new):
    i=s.index(a);j=s.index(b,i+len(a))
    return s[:i]+new+s[j:]
def patch_sources(src):
    def read(f):return (src/f).read_text(encoding="utf-8")
    def write(f,s):
        (src/f).write_text("; Ice-T PICO V0.4 modifications, 2026; original by Itay Chamiel, GPL-3.0.\n"+s,encoding="utf-8")
    s=read("vtin.asm")
    # XEGS: preserve OS ROM and all other bank bits. Disable only internal
    # BASIC/game ROM; probe real writable RAM and restore probe bytes.
    # This is a disk-launched program, not a BASIC/cartridge application.
    s=span(s,"\n\tldx topmem\n","\nendcheck\n","""
; Require OS ROM for CIO/SIO/VBI. Do not switch under OS or extended RAM.
	lda $d301
	sta pico_oldport
	and #$81
	cmp #$81
	bne pico_mapbad
	lda $2e8
	cmp #$26
	bcc pico_map
	bne pico_memlobad
	lda $2e7
	cmp #$52
	bcs pico_memlobad
pico_map
	lda pico_oldport
	ora #$42
	sta $d301
; Check actual address ranges needed by the fixed screen/data layout.
; The test restores every byte, including on failed readback.
	ldx #0
pico_probe_loop
	lda pico_probe_lo,x
	sta pico_probe_read+1
	sta pico_probe_write+1
	lda pico_probe_hi,x
	sta pico_probe_read+2
	sta pico_probe_write+2
	jsr pico_probe_read
	sta pico_oldbyte
	eor #$ff
	sta pico_pattern
	jsr pico_probe_write
	jsr pico_probe_read
	cmp pico_pattern
	bne pico_probe_bad
	lda pico_oldbyte
	jsr pico_probe_write
	inx
	cpx #4
	bne pico_probe_loop
	jmp endcheck
pico_probe_bad
	lda pico_oldbyte
	jsr pico_probe_write
	lda pico_oldport
	sta $d301
	jsr prntbad
	ldx #>bd48
	ldy #<bd48
	jsr prntin
	jmp endcheck
pico_memlobad
	jsr prntbad
	ldx #>bdmem
	ldy #<bdmem
	jsr prntin
	jmp endcheck
pico_mapbad
	jsr prntbad
	ldx #>bdmap
	ldy #<bdmap
	jsr prntin
	jmp endcheck
pico_probe_read
	lda $ffff
	rts
pico_probe_write
	sta $ffff
	rts
pico_oldport .byte 0
pico_oldbyte .byte 0
pico_pattern .byte 0
pico_probe_lo .byte $ff,$ff,$00,$ff
pico_probe_hi .byte $7f,$9f,$a0,$bf
""")
    s=one(s,"\nendcheck\n\tldx #$20\n\tlda #12\n\tsta iccom+$20\n\tjsr ciov","\nendcheck")
    s=span(s,"\nbadtext\n","\nretdsmsg\n",'''
badtext
	.byte 155,155
	.byte "Ice-T PICO XEGS memory check failed.",155
	.byte "Boot with OPTION, no cartridge.",155
	.byte "Keyboard connected, stock OS ROM.",155,155
bd48
	.byte "* Required RAM not writable.",155
bdmem
	.byte "* MEMLO above $2651.",155
bdmap
	.byte "* OS/self-test ROM mapping invalid.",155
''')
    # Remove obsolete R: test data.
    s=one(s,'inrname .byte "R:", 155','')
    write("vtin.asm",s)
    s=read("vtv.asm")
    s=one(s,"bcount\t= 747","bcount\t= pico_count")
    s=span(s,"\nmenudta\n","\nmnquitw\n",'''
menudta
	.byte 0,0,80
	.byte +$80, "   Menu | "
	.byte " Terminal "
	.byte +$80, " Options   Settings "
	.byte +$80, "          "
	.byte +$80, "                  | Ice-T PICO"
mnmnuxdt
	.byte 3,1,10
	.byte 10,0,20,0,30,0
''')
    # The original menu is exactly 80 cells. Replacement above is also 80.
    s=one(s,'\t.word file-1\n','')
    s=one(s,'"No R: handler present!!"','"PICO OPEN ERROR: 0     "')
    s=span(s,"\nsetmnu\n","\noptmnu\n",'''
setmnu
	.byte 30,1,47,5
	.byte +$80, " Local echo   "
	.byte " Auto wrap    "
	.byte " Delete code  "
setmnudta
	.byte 1,3,14
	.byte 32,2,32,3,32,4
settbl
	.word setloc-1
	.word setwrp-1
	.word setdel-1
''')
    s=span(s,"\nsetbpsw\n","\nsetlocw\n","\n")
    s=span(s,"\nsetbtsw\n","\nsetwrpw\n","\n")
    s=span(s,"\nsavcfgw\n","\nsetclow\n","\n")
    s=span(s,"\nscrnname .byte","\nkeytab\n","\n")
    s=span(s,"\nfilwin\n","\n;  End of data","\n")
    s=one(s,'rname .byte "R:"\n','')
    s=span(s,"\ncfgname\n","\ngraftabl\n",'''
localecho .byte 0
click     .byte 0
curssiz   .byte 6
finescrol .byte 0 ; faster jump scroll by default
autowrap  .byte 1
delchr    .byte 0
bckgrnd   .byte 0
bckcolr   .byte 0
''')
    s=one(s,"banksw\t= $d301\n\nbank0 = $ff\nbank4 = $ef\n","")
    # Remove splash/logo bytes altogether; upstream attribution remains
    # in the source/license and the main menu. Keep the 80-cell menu.
    s=span(s,"\ntilmesg1\n","\n;  End of data","\n")
    s=one(s,"                  | Ice-T PICO","        | Ice-T PICO 0.4      ")
    write("vtv.asm",s)
    s=read("vt11.asm")
    s=span(s,"\n\tjsr close2\n\n\tldx #$20\n\tlda #3","\nreset\n","\n; Built-in settings only; no config disk access.\n\tjmp interr\n")
    s=one(s,"\ndoquit\n\tlda #2\n\tsta 82\n\tjsr buffdo\n\tjsr close2","\ndoquit\n\tlda #2\n\tsta 82\n\tjsr pico_close")
    s=one(s,"\tlda #0\n\tsta 767\n\tjmp ($a)","\tlda #0\n\tsta 767\n\tjmp $e477 ; cold start rather than live DOS return")
    # Remove all expanded RAM probing: the original routine overwrites
    # $4000 and writes whole PORTB values, unsafe on stock XEGS.
    s=span(s,"\n\tlda #bank0\n\tsta banksw","\n\tjsr rslnsize","\n")
    # No config reload or unused disk drive state.
    s=span(s,"\nnorst\n","\ninterr\n","\nnorst\n")
    s=one(s,"\tlda drive\n\tclc\n\tadc #49\n\tsta fldrive\n","")
    s=span(s,"\nsetbps ;","\nsetloc ;","\n")
    s=span(s,"\nsetbts ;","\nsetwrp ;","\n")
    s=span(s,"\nsavcfg ;","\n; --- Menu Doer ---","\n")
    # No splash drawing, acknowledgement wait, or second full clear.
    s=span(s,"\n\tlda #17\n\tsta x\n\tlda #5\n\tsta y","\n\tjsr ropen","\n")
    s=one(s,"\tjsr getkeybuff\n\tjsr clrscrn\n","\n")
    # All startup tables are ready. Enter terminal directly; Shift-ESC
    # retains the original menu. Initialise menu/terminal state explicitly.
    s=one(s,"\n\tjmp mnmnloop\nmnmenu\n","\n\tlda #0\n\tsta baktow\n\tsta mnmenux\n\tsta mnlnofbl\n\tjmp connect\nmnmenu\n")
    # Display distinct startup failure codes and accept SELECT as well
    # as keyboard input. Do not enter the VT parser after a rejected OPEN.
    s=one(s,"\tldx #>norhw\n\tldy #<norhw\n\tjsr drawwin","\tlda pico_open_error\n\tclc\n\tadc #48\n\tsta norhw+4+17\n\tldx #>norhw\n\tldy #<norhw\n\tjsr drawwin")
    s=one(s,"\tjsr getkey\n\tjmp doquit\nropok","\npico_fail_wait\n\tlda $d01f\n\tand #2\n\tbeq pico_fail_exit\n\tlda 764\n\tcmp #255\n\tbeq pico_fail_wait\npico_fail_exit\n\tjmp doquit\nropok")
    write("vt11.asm",s)
    s=read("vt12.asm")
    s=span(s,"\nropen ; Sub to open R: (uses config)","\n; Close #2","\nropen\n\tjmp pico_open\n")
    s=span(s,"\n; Close #2","\ngetscrn ;","\ndobreak\n\tjmp pico_key_disabled\n")
    s=one(s,"\tjsr ciov\t    ; of built-in buffer","\tjsr pico_status")
    if s.count("\tjsr ciov")!=2:raise ValueError("unexpected vt12 read sites")
    s=s.replace("\tjsr ciov","\tjsr pico_read")
    write("vt12.asm",s)
    s=read("vt21.asm")
    if s.count("\tjsr ciov")!=2 or s.count("\tjmp ciov")!=1:raise ValueError("unexpected VT reply sites")
    s=one(s,"\nconnect\n","\nconnect\n\tlda #255\n\tsta pico_clock_second\n")
    write("vt21.asm",s.replace("\tjsr ciov","\tjsr pico_write").replace("\tjmp ciov","\tjmp pico_write"))
    s=read("vt22.asm")
    s=one(s,"\tjmp prntscrn","\tjmp pico_key_disabled")
    s=one(s,"\tsta icbah+$20\n\tjmp ciov\nspshkey","\tsta icbah+$20\n\tjmp pico_write\nspshkey")
    s=span(s,"\nprntscrn\n","\n; Status line doers","\n")
    # Clock drawing used to occur on every idle-loop iteration.
    # Skip it if the same clock second was already rendered; force a
    # refresh when entering terminal after any menu.
    s=one(s,"\nclokdo\n\tldy #39","\nclokdo\n\tlda clockdat+1\n\tcmp pico_clock_second\n\tbne pico_clock_draw\n\trts\npico_clock_draw\n\tsta pico_clock_second\n\tldy #39")
    write("vt22.asm",s)
    s=read("vt3.asm")
    s=span(s,"\nbkfil\n","\nscreenget\n","\n")
    s=span(s,"\nnumber\n","\nchkclok","\n")
    s=one(s,"minibuf .ds $800",'minibuf\n\t.include pico_serial.asm\n\t.guard *-minibuf <= $800, "PICO adapter exceeds original minibuf"')
    s=one(s,"\nbuffer\n","\nbuffer\n\t.guard buftop-buffer >= $1000, \"Need at least 4K receive ring\"")
    write("vt3.asm",s)
    shutil.copy2(HERE/"pico_serial.asm",src/"pico_serial.asm")

def check_xex(path):
    data=path.read_bytes()
    if data[:2]!=b"\xff\xff":raise ValueError("Not an Atari XEX")
    p=2;runad=False;initad=False
    while p<len(data):
        if data[p:p+2]==b"\xff\xff":p+=2;continue
        if p+4>len(data):raise ValueError("short segment header")
        start,end=struct.unpack_from("<HH",data,p);p+=4
        n=end-start+1
        if n<=0 or p+n>len(data):raise ValueError("invalid segment")
        runad|=start<=0x2e0 and end>=0x2e1
        initad|=start<=0x2e2 and end>=0x2e3
        p+=n
    if not(runad and initad):raise ValueError("Missing RUNAD/INITAD")
    print(path,len(data),hashlib.sha256(data).hexdigest())

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--atasm",required=True,help="Path to ATasm executable")
    p.add_argument("--upstream",help="Existing clean checkout of pinned Ice-T revision")
    p.add_argument("--out",default="build-icet-pico",help="New output directory")
    a=p.parse_args()
    exe=Path(a.atasm).resolve()
    if not exe.is_file():p.error("ATasm executable not found")
    out=Path(a.out).resolve()
    if out.exists():p.error("Output directory already exists; choose a fresh one")
    out.mkdir(parents=True)
    if a.upstream:up=Path(a.upstream).resolve()
    else:
        up=out/"upstream"
        run("git","clone","--no-checkout",UPSTREAM,up)
        run("git","-C",up,"checkout","--detach",REV)
    if git(up,"rev-parse","HEAD")!=REV or git(up,"status","--porcelain","--untracked-files=no"):
        raise ValueError("Need clean pinned upstream revision "+REV)
    font=(up/"IceT-48K/vt.fnt").read_bytes()
    if hashlib.sha1(b"blob "+str(len(font)).encode()+b"\0"+font).hexdigest()!=FONT:
        raise ValueError("Upstream font mismatch")
    original=out/"baseline-src";src=out/"icet-pico-src"
    for dst in (original,src):
        shutil.copytree(up/"IceT-48K",dst)
        shutil.copy2(up/"LICENSE",dst/"LICENSE")
        # Original 850 loader is not needed/distributed in this port.
        for f in ("vt.asm","notice.asm","build.sh"):
            (dst/f).unlink(missing_ok=True)
    baseline=out/"ICET48.XEX";candidate=out/"ICET100.XEX"
    run(exe,"-mae","-o"+str(baseline),"vtsend.asm",cwd=original)
    check_xex(baseline)
    patch_sources(src)
    run(exe,"-mae","-o"+str(candidate),"-l"+str(out/"ICETPICO.LAB"),"vtsend.asm",cwd=src)
    check_xex(candidate)
    shutil.copy2(HERE/"build_icet.py",src/"build_icet.py")
    shutil.copy2(HERE/"README.md",src/"PICO-PORT.md")
    # Preserve the commissioned 9600 executable byte-for-byte.
    # Build the 19200 profile from an independent copy, differing only
    # in the OPEN operation, expected rate code and menu identification.
    fast=out/"icet-19200-src"
    shutil.copytree(src,fast)
    adapter=fast/"pico_serial.asm"
    a=adapter.read_text(encoding="utf-8")
    a=one(a,"    sta pico_attempted\n    sta pico_aux\n","    sta pico_attempted\n    lda #2 ; OPEN 19200\n    sta pico_aux\n")
    a=one(a,"    lda pico_reply+7\n    cmp #1","    lda pico_reply+7\n    cmp #2")
    a=one(a,"AUX2=$54, 9600 8N1.","AUX2=$54, 19200 8N1.")
    adapter.write_text(a,encoding="utf-8")
    menu=fast/"vtv.asm"
    m=menu.read_text(encoding="utf-8")
    m=one(m,"        | Ice-T PICO 0.4      ","        | Ice-T PICO 19200    ")
    menu.write_text(m,encoding="utf-8")
    fast_candidate=out/"ICE19200.XEX"
    run(exe,"-mae","-o"+str(fast_candidate),"-l"+str(out/"ICE19200.LAB"),"vtsend.asm",cwd=fast)
    check_xex(fast_candidate)
    (fast/"BAUD.txt").write_text("19200 8N1, no flow control; experimental hardware profile.\n",encoding="utf-8")
    print("Built original and two Ice-T PICO profiles; 19200 hardware testing remains required.")
if __name__=="__main__":main()
