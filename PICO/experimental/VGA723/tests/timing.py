"""Model both SMs at a common divider with DMA-fed FIFOs."""
from pathlib import Path
src=(Path(__file__).resolve().parents[1]/'firmware/wifi/termvideo.pio').read_text()
def code(src):
    ops=[];labels={}
    for raw in src.splitlines():
        s=raw.partition(';')[0].strip()
        if not s or s.startswith('.'):continue
        if s.endswith(':'):labels[s[:-1]]=len(ops);continue
        cmd,_,delay=s.partition(' [')
        ops.append((cmd.replace(',','').split(),1+int(delay.rstrip(']') or 0)))
    return ops,labels
_,a,b=src.split('.program ')
sync,sl=code(a.partition('\n')[2])
rgb,rl=code(b.partition('\n')[2])
def step(ops,labels,pc,x):
    op,d=ops[pc]
    pc=(pc+1)%len(ops)
    if op[0]=='jmp':
        if x:pc=labels[op[-1]]
        x-=1
    elif op[:2]==['set','x']:x=int(op[2])
    elif op==['mov','x','isr']:x=639
    return op,d,pc,x
pc=x=t=0
for line in range(525):
    changes=[]
    while True:
        op,d,pc,x=step(sync,sl,pc,x)
        if op==['out','pins','2']:changes.append(t)
        if op==['irq','4']:irq=t
        t+=d
        if not pc:break
    assert changes==[1600*line+i for i in (0,32,224)]
    assert t==1600*(line+1)
    assert rgb[0]==(['wait','1','irq','4'],1)
    u=irq+1;r=z=0;active=[]
    while True:
        op,d,r,z=step(rgb,rl,r,z)
        if op==['out','pins','3']:active.append(u)
        if op==['set','pins','0']:assert u==t
        u+=d
        if not r:break
    assert active==list(range(t-1280,t,2))
assert t==840000
print("PASS 525 lines, 640 RGB pixels, 16/96/48 porch/sync/porch, fed FIFO model")
