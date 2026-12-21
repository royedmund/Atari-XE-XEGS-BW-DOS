"""Emulate Atari OS calls for the dual-display clients."""
import struct
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from py65.devices.mpu6502 import MPU
from build_term80 import build,BUF,CH,SHFLOK

def exercise(name,fail=False):
    cpu=MPU()
    m=cpu.memory
    data=build(name)[2:]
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
    auto=True
    char=155
    def run(stop=0xe459):
        begin=cpu.processorCycles
        for i in range(200000):
            if auto and i%64==0:m[20]=(m[20]+1)&255
            if cpu.pc==0xe456:
                m[0x353]=1
                if m[0x352]==7:
                    assert m[SHFLOK]==0
                    cpu.a=char
                    m[CH]=255
            cpu.step()
            if cpu.pc==stop:return cpu.processorCycles-begin
        raise AssertionError(hex(cpu.pc))
    def packet(block=255,content=bytes(40),scroll=0,connected=1):
        m[0x303]=1
        m[BUF:BUF+48]=list(b'WF1')+[1,connected,block,scroll,86]+list(content)
        return run()
    run()
    assert m[0x30a]==(21,23,25,26,28,30,32)[('TERM80','TERM30','VGATEST','VGAALT','ANSI80','VGA8','NETTERM').index(name)]
    if fail:
        m[0x303]=0x90
        run()
        assert m[0x30a]==2
        m[0x303]=1
        m[BUF:BUF+3]=b'WF1'
        for i in range(15000):
            if i%64==0:m[20]=(m[20]+1)&255
            cpu.step()
        start=0x8000+6*40+31
        assert m[start:start+2]==[ord('9')-32,ord('0')-32]
        m[CH]=28
        run(0x1003)
        assert m[0x230:0x232]==[64,156]
        print(name,'preserved SIO 90 after close PASS')
        return
    if name.startswith('TERM') or name in ('ANSI80','NETTERM'):
        m[CH]=1
        packet(6,connected=0)
        assert m[0x30a]==155 and m[0x30b]&2
    packet()
    assert m[0x30a]==0
    assert bytes(m[0x80a2:0x80a9])==bytes(ord(c)-32 for c in 'SESSION')
    if not name.startswith('VGA'):
        auto=False
        m[20]=250
        for char in b'fastfetch'+bytes([126,127,28,29,30,31,155]):
            tag=m[0x30b]
            m[CH]=1
            packet(8)
            assert m[0x30a]==char and m[0x30b]==(tag^1)|2
        # Simulate the next SIO response and 15 idle ticks across wraparound.
        m[0x303]=1
        for tick in range(16):
            m[20]=(250+tick)&255
            for _ in range(500):
                cpu.step()
                assert cpu.pc!=0xe459
        m[20]=10
        run()
        assert m[0x30a]==0 and not m[0x30b]&2
        print(name,'immediate keys, alternating tags, idle refresh and wrap PASS')
        auto=True
    m[0xd01f]=5
    packet()
    assert m[0x30a]==2
    m[0x303]=1
    run(0x1003)
    assert m[0x230:0x232]==[64,156] and m[SHFLOK]==64
    print(name,'launch, dashboard, close, restore PASS')
for name in ('TERM80','TERM30','VGATEST','VGAALT','ANSI80','VGA8','NETTERM'):exercise(name)
exercise('VGA8',True)
