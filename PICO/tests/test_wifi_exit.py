from pathlib import Path
import sys, struct
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from py65.devices.mpu6502 import MPU
from build_wifi import build, SCREEN, BUF, CH
from pico_ui import codes

def exercise(name, fault):
    cpu=MPU(pc=0x4000)
    m=cpu.memory
    data=build(name)[2:]
    while data:
        lo,hi=struct.unpack('<HH',data[:4])
        m[lo:hi+1]=data[4:5+hi-lo]
        data=data[5+hi-lo:]
    cpu.stPushWord(0x1fff)
    m[0x350]=255
    m[0xd01f]=7
    m[0x22f]=34
    m[0xe456]=m[0xe459]=96
    ops=[]
    def row(n):
        return ''.join(chr(32+(v&127)) for v in m[SCREEN+n*40:SCREEN+n*40+40])
    for step in range(90000):
        if cpu.pc==0x2000:break
        if step%16==0:m[20]=(m[20]+1)&255
        if cpu.pc==0xe456:
            m[0x353]=1
            if m[0x352]==7:cpu.a=27;m[CH]=255
        if cpu.pc==0xe459:
            assert m[0x303]==64
            m[0x303]=1
            if m[0x302]==0x52:
                assert m[0x300:0x303]==[49,2,82] and m[0x308:0x30c]==[0,1,4,0]
                ops.append('post' if ops else 'pre')
                if fault==ops[-1]:m[0x303]=138
            else:
                assert m[0x302]==113
                op=m[0x30a]
                ops.append(op)
                line='D1 PRE 00 ON 00 END 00 LAST 00'
                if fault=='sd':line=line.replace('END 00','END 81')
                if fault=='offline':line=line.replace('ON 00','ON FF')
                if fault=='legacy':line=''
                m[BUF:BUF+48]=b'WF1'+bytes([1,0,16,0,0])+codes(line.ljust(40))
                if op==0:m[CH]=28
                if (op==2 and fault=='close') or (op==0 and fault=='poll'):m[0x303]=138
                if fault=='bad' and op==5:m[BUF]=0
        if step%256==0 and 'EXIT TO BW' in row(22):m[CH]=28
        cpu.step()
    assert cpu.pc==0x2000 and m[0x22f]==34,(ops,cpu.pc)
    if fault=='poll':assert 'FAIL 8A' in row(4)
    if fault=='close':assert 'CLOSE 8A' in row(4)
    if fault=='bad':assert 'FAIL 01' in row(4)
    if fault=='pre':assert ops==['pre'] and 'PRE  8A' in row(6)
    elif name=='WIFICHK' and fault in ('ok','post'):
        assert ops==['pre',5,0,2,'post'] and ('AFTER 8A' if fault=='post' else 'AFTER 01') in row(6)
    else:assert ops[-1]==2 and 'post' not in ops
    print(name,fault,'PASS',ops)

if __name__=='__main__':
    for app in ('WIFI','IPCONFIG','WIFICHK'):
        for case in ['ok','poll','bad','close']+(['sd','pre','post','legacy','offline'] if app=='WIFICHK' else []):
            exercise(app,case)
