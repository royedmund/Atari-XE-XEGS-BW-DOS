"""Exercise every public SIO request through both generated interfaces."""
import sys,hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
from py65.devices.mpu6502 import MPU
from asm6502 import ASM
import pico_protocol as api

api.generate(check=True)
# Freeze the surviving original calls, excluding explicitly retired IDs. New IDs may be appended without editing this test.
v1=[row for row in api.registry() if row['id'] in (1, 2, 3, 4, 10, 11, 12, 13, 14, 15, 16, 17, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 73, 75, 76, 77, 80, 81, 82, 83, 84, 85)]
assert hashlib.sha256(json.dumps(v1,sort_keys=True).encode()).hexdigest()=='07e6c8be4009cfb1abd431c90ec1ded983b51a2d70fc2f17564089429297a288',"Published v1 call changed"
rows={r['id']:r for r in api.registry()}
assert len(rows)==len(api.registry())
assert not {72,74,87}.intersection(rows)
assert rows[88]['aux1']==30 and rows[88]['command']==113
for n in range(256):
    assert api.rgb332(round((n&7)*255/7),round(((n>>3)&7)*255/7),(n>>6)*85)==n
assert rows[78]['steps']==[66,63,60,62] and rows[78]['length']==48
assert rows[90]['name']=='fw_check' and rows[90]['command']==0x46
assert rows[91]['name']=='fw_status' and rows[91]['command']==0x48
assert not any(r.get('command') in (0x47,0x4a) for r in rows.values())
for dst,size in [(0x6000,47),(0x4001,48),(0xfff0,48)]:
    try:api.bind(ASM(0x4000),dst,size,'timesync')
    except ValueError:pass
    else:raise AssertionError('invalid clock buffer')
listing=(root/'sdk/PICOBUS.LST').read_bytes().split(b'\x9b')
assert listing[-1]==b'' and all(len(l)<=110 for l in listing)
lines={int(l.split()[0]):l for l in listing if l}
assert list(lines)==sorted(lines) and len(lines)==len(listing)-1
assert lines[22].startswith(b'22 REM ') and lines[8548].startswith(b'8548 REM ')
def values(line):return list(map(int,line.split(b' DATA ')[1].split(b',')))
code=bytes(v for no,l in lines.items() if 9000<=no<10000 and l.split()[1]==b'DATA' for v in values(l))
assert code==api.usr()
buf=0x61e3
def execute(program,entry,args,expected,wire,status=1,corrupt=False):
    cpu=MPU();m=cpu.memory;cpu.pc=entry
    m[entry:entry+len(program)]=program
    cpu.stPushWord(0x1fff)
    if args is not None:
        for v in reversed(args):cpu.stPush(v&255);cpu.stPush(v>>8)
        cpu.stPush(len(args))
    cpu.a=5;cpu.x=1
    calls=0
    for _ in range(1000):
        if cpu.pc==0x2000:break
        if cpu.pc==0xe459:
            assert bytes(m[0x300:0x30c])==expected,(m[0x300:0x30c],expected)
            calls+=1;m[0x303]=status;m[0xe459]=0x60
            if wire.direction==64:
                m[buf:buf+len(wire.magic)]=wire.magic
                if wire.command==115:m[buf+38]=expected[10]
                if corrupt:m[buf]^=1
        cpu.step()
    assert cpu.pc==0x2000 and cpu.sp==255
    assert calls==int(expected is not None)
    return cpu.a if args is None else m[212]+256*m[213]

for i,(name,w,l,h) in api.OPS.items():
    wire=api.bus.WIRES[w]
    lo=5 if l=='A' else l
    hi={'X':1,'tag':89,'key':91}.get(h,h)
    expected=bytes([109,1,wire.command,wire.direction,buf&255,buf>>8,wire.timeout,0,wire.length,0,lo,hi])
    a=ASM(0x4000);api.bind(a,buf,130,name);native=a.finish()
    assert execute(native,0x4000,None,expected,wire)==1,name
    assert execute(native,0x4000,None,expected,wire,139)==0
    if wire.magic:assert execute(native,0x4000,None,expected,wire,corrupt=True)==0
    op,cmd,dr,n,t,low,high,ml,*sig=values(lines[10000+i*10])
    assert op==i and bytes(sig)==wire.magic and ml==len(sig)
    if low==255:low=5
    if high==255:high=1
    if cmd==113:high={254:89,253:91}[high]
    args=[buf,cmd,dr,n,t,low+256*high]
    for status in (1,139):
        assert execute(code,0x43f4,args,expected,wire,status)==status
for n in [0,1,5,7]:assert execute(code,0x4100,[1]*n,None,None)==0
try:api.bind(ASM(0x4000),buf,129,'sd_write')
except ValueError:pass
else:raise AssertionError('short buffer')
print('PASS',len(api.OPS),'native calls, BASIC DATA and relocatable USR stub, SIO errors, stack balance')
