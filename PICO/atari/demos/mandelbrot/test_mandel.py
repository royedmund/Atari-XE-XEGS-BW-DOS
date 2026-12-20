"""Execute the complete 6502 COM with emulated CIO and SIO; check every tile."""
import sys,struct
from pathlib import Path
from py65.devices.mpu6502 import MPU
root=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(root/'tools'))
import build_mandel as demo
demo.generate(check=True)
xex,labels=demo.native(True)
def run(fail=None,abort=False):
    m=MPU();ram=m.memory;pos=2
    while pos<len(xex):
        start,end=struct.unpack_from('<HH',xex,pos);pos+=4
        n=end-start+1;ram[start:end+1]=xex[pos:pos+n];pos+=n
    m.pc=ram[0x2e0]+256*ram[0x2e1];m.stPushWord(0x1fff)
    ram[0xd01f]=7;ram[0xe456]=ram[0xe459]=0x60
    rows=[];requests=[];active=False
    for steps in range(20_000_000):
        if m.pc==0x2000:break
        if m.pc==0xe459:
            cmd,dr,lo,hi=ram[0x302],ram[0x303],ram[0x30a],ram[0x30b]
            assert ram[0x300:0x302]==[109,1] and not hi
            assert ram[0x304]+256*ram[0x305]==demo.BUF
            requests.append((cmd,lo))
            ram[0x303]=1
            if fail==len(requests):
                ram[0x303]=139
            elif cmd==0x74:
                assert dr==64 and ram[0x308]==12
                if lo==1:active=True
                if lo==2:active=False
                ram[demo.BUF:demo.BUF+12]=b'GFX1'+bytes([1,active,128,2,224,1,8,84])
            elif cmd==0x75:
                assert active and lo==7 and dr==128 and ram[0x308]==84
                buf=bytes(ram[demo.BUF:demo.BUF+84])
                y=int.from_bytes(buf[:2],'little');assert y==len(rows)*8 and buf[2:4]==b'\x08\0'
                expected=bytes(demo.fractal(-160+3*x,-90+3*y//8) for x in range(80))
                assert buf[4:]==expected,(y,[(i,a,b) for i,(a,b) in enumerate(zip(buf[4:],expected)) if a!=b][:5])
                rows.append(buf[4:])
                if abort:ram[0xd01f]=5
            else:raise AssertionError(cmd)
        # Exit once the full picture is visible, or while waiting after errors.
        if m.pc==labels['watch']:
            ram[0xd01f]=5
        m.step()
    else:raise AssertionError('execution did not finish')
    assert m.sp==255 and not active
    return rows,requests,steps

rows,calls,steps=run()
assert len(rows)==60 and calls[:2]==[(0x74,0),(0x74,1)] and calls[-1]==(0x74,2)
print('PASS 4800 exact Q6 tile colours,',steps,'6502 instructions')
assert run(fail=1)[1]==[(0x74,0)]
assert run(fail=2)[1]==[(0x74,0),(0x74,1),(0x74,2)]
assert run(fail=4)[1][-1]==(0x74,2)
assert len(run(abort=True)[0])==1
print('PASS unsupported firmware, open/write failure, SELECT cleanup and balanced stack')
