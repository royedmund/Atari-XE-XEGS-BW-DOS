"""Ice-T PICO 0.2: reproducible original 48K build and native SIO derivative.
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
        (src/f).write_text("; Ice-T PICO V0.2 modifications, 2026; original by Itay Chamiel, GPL-3.0.\n"+s,encoding="utf-8")
    s=read("vtin.asm")
    s=span(s,"\nmemok\n","\nendcheck\n","""
memok
; No R: handler. Refuse DOS reserved memory beyond original start.
	lda $2e8
	cmp #$26
	bcc endcheck
	bne picomembad
	lda $2e7
	cmp #$52
	bcc endcheck
picomembad
	jsr prntbad
	ldx #>bdmem
	ldy #<bdmem
	jsr prntin
""")
    s=one(s,"\nendcheck\n\tldx #$20\n\tlda #12\n\tsta iccom+$20\n\tjsr ciov","\nendcheck")
    s=one(s,'\t.byte "have to prepend an R: handler"\n\t.byte " to the", 155\n\t.byte "program as described in the d"\n\t.byte "ocs.", 155','\t.byte "need Pico terminal firmware.", 155')
    s=one(s,"\nretdsmsg\n",'\nbdmem\n\t.byte "* MEMLO above $2651!", 155\nretdsmsg\n')
    write("vtin.asm",s)
    s=read("vtv.asm")
    s=one(s,"bcount\t= 747","bcount\t= pico_count")
    for label,target in [("file","pico_menu_disabled"),("setbps","pico_settings_disabled"),("setbts","pico_settings_disabled"),("savcfg","pico_settings_disabled")]:
        s=one(s,"\t.word "+label+"-1","\t.word "+target+"-1")
    s=one(s,"baudrate  .byte 15","baudrate  .byte 14 ; fixed 9600")
    s=one(s,'"No R: handler present!!"','"PICO terminal not ready"')
    write("vtv.asm",s)
    s=read("vt11.asm")
    s=span(s,"\n\tjsr close2\n\n\tldx #$20\n\tlda #3","\nreset\n","\n; Built-in settings only; no config disk access.\n\tjmp interr\n")
    s=one(s,"\ndoquit\n\tlda #2\n\tsta 82\n\tjsr buffdo\n\tjsr close2","\ndoquit\n\tlda #2\n\tsta 82\n\tjsr pico_close")
    s=one(s,"\tlda #0\n\tsta 767\n\tjmp ($a)","\tlda #0\n\tsta 767\n\tjmp $e477 ; cold start rather than live DOS return")
    write("vt11.asm",s)
    s=read("vt12.asm")
    s=span(s,"\nropen ; Sub to open R: (uses config)","\n; Close #2","\nropen\n\tjmp pico_open\n")
    s=span(s,"\ndobreak\n","\nwait10\n","\ndobreak\n\tjmp pico_key_disabled\n")
    s=one(s,"\tjsr ciov\t    ; of built-in buffer","\tjsr pico_status")
    if s.count("\tjsr ciov")!=2:raise ValueError("unexpected vt12 read sites")
    s=s.replace("\tjsr ciov","\tjsr pico_read")
    write("vt12.asm",s)
    s=read("vt21.asm")
    if s.count("\tjsr ciov")!=2 or s.count("\tjmp ciov")!=1:raise ValueError("unexpected VT reply sites")
    write("vt21.asm",s.replace("\tjsr ciov","\tjsr pico_write").replace("\tjmp ciov","\tjmp pico_write"))
    s=read("vt22.asm")
    s=one(s,"\tjmp prntscrn","\tjmp pico_key_disabled")
    s=one(s,"\tsta icbah+$20\n\tjmp ciov\nspshkey","\tsta icbah+$20\n\tjmp pico_write\nspshkey")
    write("vt22.asm",s)
    s=read("vt3.asm")
    s=one(s,"minibuf .ds $800",'minibuf\n\t.include pico_serial.asm\n\t.guard *-minibuf <= $800, "PICO adapter exceeds original minibuf"\n\t.ds $800-(*-minibuf)')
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
    baseline=out/"ICET48.XEX";candidate=out/"ICETPICO.XEX"
    run(exe,"-mae","-o"+str(baseline),"vtsend.asm",cwd=original)
    check_xex(baseline)
    patch_sources(src)
    run(exe,"-mae","-o"+str(candidate),"-l"+str(out/"ICETPICO.LAB"),"vtsend.asm",cwd=src)
    check_xex(candidate)
    shutil.copy2(HERE/"build_icet.py",src/"build_icet.py")
    shutil.copy2(HERE/"README.md",src/"PICO-PORT.md")
    print("Built original and Ice-T PICO candidate; Altirra and hardware testing remain required.")
if __name__=="__main__":main()
