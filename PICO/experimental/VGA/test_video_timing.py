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
assert '.origin' not in a and len(rgb)+len(sync)<=32
for line in range(525):
    vs=int(line not in (490,491))
    word=(vs|2)|(vs<<2)|((vs|2)<<4)|(int(line<480)<<6)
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
        assert t<=1600
        if pc==len(sync):break
    assert changes==[(0,vs|2),(32,vs),(224,vs|2)] and t==1600 and not word
    assert irq==(317 if line<480 else None)
    if irq is None:continue
    assert [op for op,d in rgb]==[['wait','1','irq','4'],['mov','x','isr'],['out','pins','3'],['jmp','x--','pixels'],['set','pins','0']]
    assert rl['pixels']==2 and all(d==1 for op,d in rgb)
    assert 'i?24:7' in c and 'sm[1],639' in c and 'stream(1,480*80)' in c
    first=irq+1+2
    assert first==320 and first+640*2==1600
print('PASS RGB111 640x480, 525 lines, 16/96/48 pixel porch/sync/porch, fed FIFOs')
