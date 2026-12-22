from build_vga8diag import build,SCREEN,BUF,CH
from py65.devices.mpu6502 import MPU
import struct
def run(case):
    cpu=MPU();m=cpu.memory;d=build()[2:]
    while d:
        s,e=struct.unpack('<HH',d[:4]);n=e-s+1;m[s:e+1]=d[4:4+n];d=d[4+n:]
    m[0xd01f]=7;m[0x22f]=34;m[0x230]=55
    cpu.pc=4096;m[4096:4099]=[32,0,64];m[0xe459]=96
    ops=[];active=0
    for i in range(220000):
        if i%64==0:m[20]=(m[20]+1)&255
        if i==140000:m[CH]=1
        if cpu.pc==0xe459:
            cmd=m[0x302];op=m[0x30a];ops.append((cmd,op));m[0x303]=1
            if cmd==73:b=b'MIDI'+bytes([0,7,255,39 if case=='old' else 42])
            elif cmd==115:b=b'RT1!'+bytes(33)+bytes([2 if case=='busy' else 0,0,0])
            elif cmd==113:
                b=b'WF1'+bytes([0,1,8,0,86 if op in (30,0) else 16])+bytes(40)
                if (op==30 and case in ('direct','fail')) or (case=='poll' and op==0):m[0x303]=144
            elif cmd==116:
                if op==1:active=1
                if op==2:active=0
                if case=='fail' and op==1:m[0x303]=144
                b=b'GFX1'+bytes([1,active,128,2,224,1,8,84])
            else:
                assert cmd==117 and op==7 and active
                assert m[BUF:BUF+4]==[240*(ops.count((117,7))-1),0,240,0]
                assert len(set(m[BUF+4:BUF+84]))==8
                b=b''
            m[BUF:BUF+len(b)]=b
        cpu.step()
        if cpu.pc==4099:break
    assert cpu.pc==4099 and m[0x22f]==34 and m[0x230]==55 and not active
    if case in ('old','busy'):assert len(ops)==(1 if case=='old' else 2)
    elif case=='ok':assert ops[-1]==(113,2) and (113,0) in ops
    else:assert ops[-1]==(116,2) and ops.count((117,7))==(0 if case=='fail' else 2)
    print(case,'passed')
for case in ('ok','direct','busy','old','poll','fail'):run(case)
