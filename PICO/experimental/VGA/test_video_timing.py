"""Execute the RGB111 PIO source with fed FIFOs, including vertical blanking."""
from pathlib import Path
src=(Path(__file__).resolve().parents[2]/'firmware/wifi/termvideo.pio').read_text()
driver=Path(__file__).resolve().parents[2]/'firmware/wifi/vga.c'
c=driver.read_text()
assert 'base=i?10:syncbase,n=i?3:2' in c and 'syncbase=14' in c
assert c.count('if(p==13)continue;')==2
def program(part):
    ops=[];labels={}
    for raw in part.splitlines()[1:]:
        s=raw.partition(';')[0].strip().removeprefix('public ')
        if s=='.wrap_target':labels['wrap']=len(ops)
        if not s or s.startswith('.'):continue
        if s.endswith(':'):labels[s[:-1]]=len(ops);continue
        cmd,_,delay=s.partition(' [')
        ops.append((cmd.replace(',','').split(),1+int(delay.rstrip(']') or 0)))
    return ops,labels

_,a,b=src.split('.program ')
rgb,rl=program(a)
sync,sl=program(b)
assert '.origin 0' in a and len(rgb)+len(sync)<=32
for line in range(525):
    vs=int(line not in (490,491))
    word=(vs|2)|(vs<<2)|((vs|2)<<4)|(int(line<480)<<6)|(99<<7)
    changes=[];irq=None;t=pc=x=0
    while True:
        op,d=sync[pc];pc+=1
        if op[0]=='out':
            n=int(op[2]);v=word&((1<<n)-1);word>>=n
            if op[1]=='pins':changes.append((t,v))
            else:x=v
        elif op[0]=='set':x=int(op[2])
        elif op[0]=='jmp':
            if len(op)==2 or (op[1]=='!x' and not x) or (op[1]=='x--' and x):pc=sl[op[-1]]
            if op[1]=='x--':x-=1
        elif op[0]=='irq':irq=t
        else:assert op==['nop']
        t+=d
        assert t<=4000
        if pc==len(sync):break
    assert changes==[(0,vs|2),(80,vs),(560,vs|2)] and t==4000 and not word
    assert irq==(794 if line<480 else None)
    if irq is None:continue
    u=irq+1;pc=rl['start'];remaining=cell=0;active=[]
    while True:
        op,d=rgb[pc];pc+=1
        if op[0]=='out':
            if not remaining:
                assert cell<80
                word=0x0605|((line+cell)&0x1555)<<16|(3 if cell==79 else 2)<<30
                remaining=32;cell+=1
            n=int(op[2]);v=word&((1<<n)-1);word>>=n;remaining-=n
            if op[1]=='pc':pc=v
            elif op[1]=='x':x=v
            else:y=v
        elif op[0]=='jmp':pc=rl[op[1]]
        elif op[0]=='mov':
            if op[2]=='null':
                assert u==4000 and pc==rl['start']
                break
            active.append(u)
            assert (x if op[2]=='x' else y) in (5,6)
        else:assert op==['wait','1','irq','4']
        if pc==len(rgb):pc=rl['wrap']
        u+=d
        assert u<=4000
    assert active==list(range(800,4000,5)) and cell==80 and remaining==0
print('PASS 640x480 RGB111, 525 lines, 16/96/48 porch/sync/porch, fed FIFO model')
