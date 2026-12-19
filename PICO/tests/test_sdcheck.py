import sys,struct
from pathlib import Path
from py65.devices.mpu6502 import MPU
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
from build_wifi import build,CH,SCREEN,BUF
from pico_ui import codes
data=build('SDCHECK')
assert data[:2]==bytes([255,255])
for case in ['ok','timeout','legacy','missing','badrow','pre']:
    cpu=MPU(pc=0x4000)
    m=cpu.memory
    s=data[2:]
    while s:
        lo,hi=struct.unpack('<HH',s[:4])
        m[lo:hi+1]=s[4:5+hi-lo];s=s[5+hi-lo:]
    cpu.stPushWord(0x1fff)
    m[0x350]=255;m[0xd01f]=7;m[0x22f]=34
    m[0xe456]=m[0xe459]=96
    ops=[]
    for t in range(90000):
        if cpu.pc==0x2000:break
        if t%16==0:m[20]=(m[20]+1)&255
        if cpu.pc==0xe456:
            m[0x353]=1
            if m[0x352]==7:cpu.a=27;m[CH]=255
        if cpu.pc==0xe459:
            assert m[0x303]==64
            m[0x303]=1
            if m[0x302]==82:
                assert not ops and m[0x301]==2
                ops.append('D2')
                if case=='pre':m[0x303]=138
            else:
                assert m[0x302]==113
                op=m[0x30a];ops.append(op)
                if op==0:m[CH]=28
                m[BUF:BUF+48]=b'WF1'+bytes([1,0,16,op,16])+codes(('ROW '+str(op)).ljust(40))
                if case=='timeout' and op==2:m[0x303]=138
                if case=='legacy':m[BUF+7]=0
                if case=='missing' and op==5:m[0x303]=138
                if case=='badrow' and op==16:m[BUF+6]=15
        if t>24000 and t%100==0:m[CH]=28
        cpu.step()
    assert cpu.pc==0x2000 and m[0x22f]==34
    if case=='ok':
        assert ops==['D2',5,0,2,*range(14,21)]
        for op,row in enumerate([8,13,14,16,17,19,22],14):
            addr=SCREEN+1+40*row
            assert bytes(m[addr:addr+6])==codes('ROW '+str(op))
    if case in ('timeout','legacy'):assert ops[-1]==2
    if case=='pre':assert ops==['D2']
    if case=='badrow':assert ops[-1]==16
    if case=='missing':assert ops[1:3]==[5,2]
    print(case,'PASS')
