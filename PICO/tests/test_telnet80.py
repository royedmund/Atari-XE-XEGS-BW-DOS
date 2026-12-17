"""Run TELNET80.COM through the Atari OS vectors and inspect actual raster RAM."""
import struct
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from py65.devices.mpu6502 import MPU
from build_wifi import build,BUF,CH,SHFLOK
from telnet80 import LIST,STRIPS,STROKES

def exercise():
    cpu=MPU()
    m=cpu.memory
    data=build('TELNET80')[2:]
    while data:
        start,end=struct.unpack('<HH',data[:4])
        m[start:end+1]=data[4:5+end-start]
        data=data[5+end-start:]
    m[0x350]=255
    m[0xd01f]=7
    m[SHFLOK]=64
    m[0x230:0x232]=[64,156]
    m[0x1000:0x1003]=[32,0,64]
    cpu.pc=0x1000
    m[0xe456]=m[0xe459]=96
    def run(stop=0xe459):
        begin=cpu.processorCycles
        for i in range(200000):
            if i%64==0:m[20]=(m[20]+1)&255
            if cpu.pc==0xe456:
                m[0x353]=1
                if m[0x352]==7:
                    assert m[SHFLOK]==0
                    cpu.a=155
                    m[CH]=255
            cpu.step()
            if cpu.pc==stop:return cpu.processorCycles-begin
        raise AssertionError(hex(cpu.pc))
    def packet(block=255,content=bytes(40),scroll=0,connected=1):
        m[0x303]=1
        m[BUF:BUF+48]=list(b'WF1')+[1,connected,block,scroll,80]+list(content)
        return run()
    run()
    assert m[0x30a]==11
    m[CH]=1
    packet(6,connected=0)
    assert m[0x30a]==155
    packet()
    assert m[0x230:0x232]==[0,LIST>>8]
    rows=list(STRIPS)
    times=[]
    for block in range(50):
        codes=[(i+40*block)%95 | (128 if i%3==0 else 0) for i in range(40)]
        times.append(packet(block,codes))
        for i,c in enumerate(codes):
            for r,digit in enumerate(STROKES[c&127]+'0'):
                addr=rows[block//2]+r*40+20*(block%2)+i//2
                assert (m[addr]>>(4 if i%2==0 else 0))&15==int(digit,16)^(15 if c&128 else 0)
    def pixels():
        return [m[p:p+320] for p in rows]
    for n in (1,3,22,25):
        old=pixels()
        elapsed=packet(scroll=n)
        if n==1:print('Scroll cycles',elapsed)
        rows=rows[n:]+rows[:n]
        assert pixels()==old[n:]+[[0]*320]*n
        assert [m[p]+256*m[p+1] for p in range(LIST+4,LIST+254,10)]==rows
    print('Half-row cycles',min(times),max(times),'idle',packet())
    packet(49,[128]*40)
    assert m[rows[-1]+319]==255
    packet(6,connected=0)
    assert m[0x231]==0x84
    packet()
    assert not any(map(any,pixels()))
    m[0xd01f]=5
    packet()
    assert m[0x30a]==2
    run(0x1003)
    assert m[SHFLOK]==64 and m[0x230:0x232]==[64,156]

if __name__=='__main__':exercise()
