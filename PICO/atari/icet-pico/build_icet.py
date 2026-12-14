"""Ice-T PICO 0.3.1: reproducible original 48K build and native SIO derivative.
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
        (src/f).write_text("; Ice-T PICO V0.3.1 modifications, 2026; original by Itay Chamiel, GPL-3.0.\n"+s,encoding="utf-8")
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
    s=one(s,'"No R: handler present!!"','"PICO terminal not ready"')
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
    s=one(s,"                  | Ice-T PICO","        | Ice-T PICO 0.3.1    ")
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
    # Dispatch extra non-private CSI commands before the existing VT100 engine.
    s=one(s,"\ndoall\n\tcmp #72","\ndoall\n\tjsr vt03_dispatch\n\tcmp #72")
    # Bound CSI parameters; ignore malformed/intermediate sequences until final.
    s=one(s,"\tsta gogetdg\n\trts\nnobrak","\tsta gogetdg\n\tsta vt04_discard\n\trts\nnobrak")
    start=s.index("\nqmarkdo\n")
    end=s.index("\ndoall\n",start)
    s=s[:start]+"""
brakpro1
    cmp #63
    bne vt04_csi_first
    lda #1
    sta qmark
    lda #<brakpro
    sta trmode+1
    lda #>brakpro
    sta trmode+2
    rts
vt04_csi_first
    pha
    lda #<brakpro
    sta trmode+1
    lda #>brakpro
    sta trmode+2
    pla
brakpro
    sta temp
    cmp #$40
    bcs vt04_final
    lda vt04_discard
    bne vt04_ignore
    lda temp
    cmp #59
    beq vt04_sep
    cmp #48
    bcc vt04_invalid
    cmp #58
    bcs vt04_invalid
    sec
    sbc #48
    sta temp
    lda digitgot
    beq vt04_firstdigit
    lda finnum
    cmp #10
    bcc vt04_mul
    lda #99
    bne vt04_store
vt04_mul
    asl a
    asl a
    clc
    adc finnum
    asl a
    clc
    adc temp
    jmp vt04_store
vt04_firstdigit
    lda temp
vt04_store
    sta finnum
    lda #1
    sta digitgot
    rts
vt04_sep
    ldx numgot
    cpx #15
    bcs vt04_invalid
    lda finnum
    sta numstk,x
    inc numgot
    lda #255
    sta finnum
    lda #0
    sta digitgot
    rts
vt04_invalid
    lda #1
    sta vt04_discard
vt04_ignore
    rts
vt04_final
    lda vt04_discard
    beq vt04_finish
    jmp fincmnd
vt04_finish
    lda digitgot
    ora numgot
    beq vt04_command
    ldx numgot
    lda finnum
    sta numstk,x
    inc numgot
vt04_command
    lda temp
    ldx qmark
    beq doall
    jmp notbc
"""+s[end:]
    # CAN and SUB abort sequences without printing a spurious character.
    s=one(s,"\ndocan\n\tlda #0\n\tjmp regmode","\ndocan\n\tjmp fincmnd")
    s=one(s,"\tcmp #25 ; ^Y - SUB, same as CAN.","\tcmp #26 ; SUB - cancel sequence")
    # Discard unsupported OSC/DCS/PM/APC payloads, terminated by ST (or BEL).
    s=one(s,"\ndovt100    ; Gets byte from A and","\ndovt100    ; Gets byte from A and\n\tpha\n\tlda vt04_string\n\tbeq vt04_normal_byte\n\tpla\n\tjmp vt04_string_byte\nvt04_normal_byte\n\tpla")
    s=one(s,"\nesccode\n\tcmp #91","\nesccode\n\tcmp #93\n\tbeq vt04_start_string\n\tcmp #80\n\tbeq vt04_start_string\n\tcmp #94\n\tbeq vt04_start_string\n\tcmp #95\n\tbne vt04_no_string\nvt04_start_string\n\tlda #1\n\tsta vt04_string\n\tlda #0\n\tsta vt04_string_esc\n\tjmp fincmnd\nvt04_no_string\n\tcmp #91")
    # Correct invalid/equal scroll margins; preserve old region on invalid.
    s=one(s,"\tcmp numstk\n\tbcs stbm8\n\tbne stbm8\n\tlda #1\n\tsta numstk\n\tlda #24\n\tsta numstk+1","\tcmp numstk\n\tbcc vt04_bad_margin\n\tbne stbm8\nvt04_bad_margin\n\tjmp fincmnd")
    s=one(s,"\tlda numstk+1\n\tsta scrlbot\n\tlda #1\n\tsta ty\n\tsta tx\n\tdec tx","\tlda numstk+1\n\tsta scrlbot\n\tjsr vt04_home")
    s=one(s,"\thvpok1","\thvpok1") if False else s
    s=one(s,"\nhvpok1\n\tinc ty","\nhvpok1\n\tinc ty\n\tjsr vt04_origin_row")
    s=one(s,"\nfincmnd1\n\tjsr rseol","\nfincmnd1\n\tjsr vt04_clamp_row\n\tjsr rseol")
    s=one(s,"\tlda numstk\n\tcmp #1 ; Set arrowkeys mode","\tlda numstk\n\tcmp #6\n\tbne vt04_no_origin\n\tlda modedo\n\tsta vt04_origin\n\tjsr vt04_home\n\tjmp fincmnd1\nvt04_no_origin\n\tcmp #1 ; Set arrowkeys mode")
    # Only supported DA and DSR requests receive answers.
    s=one(s,"\tjsr decid\n\tjmp fincmnd\nnoda","\tlda numgot\n\tbeq vt04_da_reply\n\tlda numstk\n\tbeq vt04_da_reply\n\tcmp #255\n\tbne vt04_da_ignore\nvt04_da_reply\n\tjsr decid\nvt04_da_ignore\n\tjmp fincmnd\nnoda")
    s=one(s,"\tlda numgot\n\tcmp #0\n\tbne dsr1\n\tlda #5\n\tsta numstk","\tlda numgot\n\tbne dsr1\n\tjmp fincmnd")
    s=one(s,"\tlda ty\ncprlp1","\tlda ty\n\tldx vt04_origin\n\tbeq cprlp1\n\tsec\n\tsbc scrltop\n\tclc\n\tadc #1\ncprlp1")
    s=one(s,"\tcmp #8\n\tbne sgrlp\n\tlda #1\n\tsta invsbl\n\tjmp sgrlp","\tcmp #8\n\tbne vt03_sgr_more\n\tlda #1\n\tsta invsbl\n\tjmp sgrlp\nvt03_sgr_more\n\tjsr vt03_sgr_reset\n\tjmp sgrlp")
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
    s=one(s,"minibuf .ds $800",'minibuf\n\t.include pico_serial.asm\n\t.include vt03.asm\n\t.guard * < buftop, "PICO adapter exceeds available memory"')
    s=one(s,"\nbuffer\n","\nbuffer\n\t.guard buftop-buffer >= $1000, \"Need at least 4K receive ring\"")
    write("vt3.asm",s)
    shutil.copy2(HERE/"pico_serial.asm",src/"pico_serial.asm")
    shutil.copy2(HERE/"vt03.asm",src/"vt03.asm")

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
    baseline=out/"ICET48.XEX"
    run(exe,"-mae","-o"+str(baseline),"vtsend.asm",cwd=original)
    check_xex(baseline)
    patch_sources(src)
    # Each output has a fixed rate; raw ownership is never reopened at a
    # different rate during an active session. Include matching source.
    for name,code,baud in [("ICET031",1,9600),("ICE4800",4,4800),("ICE19200",2,19200)]:
        variant=out/(name+"-src")
        shutil.copytree(src,variant)
        adapter=variant/"pico_serial.asm"
        adapter.write_text(one(adapter.read_text(encoding="utf-8"),"pico_rate .byte 1",f"pico_rate .byte {code}"),encoding="utf-8")
        candidate=out/(name+".XEX")
        run(exe,"-mae","-o"+str(candidate),"-l"+str(out/(name+".LAB")),"vtsend.asm",cwd=variant)
        check_xex(candidate)
        shutil.copy2(HERE/"build_icet.py",variant/"build_icet.py")
        shutil.copy2(HERE/"README.md",variant/"PICO-PORT.md")
        (variant/"BAUD.txt").write_text(str(baud)+" 8N1\n",encoding="utf-8")
    shutil.copy2(HERE/"build_icet.py",src/"build_icet.py")
    shutil.copy2(HERE/"README.md",src/"PICO-PORT.md")
    print("Built original and Ice-T PICO candidate; Altirra and hardware testing remain required.")
if __name__=="__main__":main()
