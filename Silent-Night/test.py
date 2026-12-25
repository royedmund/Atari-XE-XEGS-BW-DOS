from score import row
"""Execute the DOS file on a 6502 with simulated clock, keys and GTIA."""
from build import build,events,SYSTEMS,MPU,Path,unpack
from collections import defaultdict

labels=build()
for standard,(clock,lines,base) in enumerate(SYSTEMS):
    cpu=MPU()
    m=cpu.memory
    raw=Path('CAROL.COM').read_bytes()
    assert raw[:2]==b'\xff\xff'
    raw=raw[2:]
    while raw:
        a,b=unpack('<HH',raw[:4])
        m[a:b+1]=raw[4:5+b-a]
        raw=raw[5+b-a:]
    cpu.pc=m[736]+256*m[737]
    cpu.stPushWord(0x1233)  # mock return address for DOS
    m[0xd014]=15 if standard else 1
    saved=[559,560,561,755,756,*range(708,713)]
    for i,x in enumerate(saved):
        m[x]=10+i
    def run(stop):
        start=cpu.processorCycles
        for _ in range(5000):
            cpu.step()
            if cpu.pc==stop:
                return cpu.processorCycles-start
        raise RuntimeError(hex(cpu.pc))
    def step(key=255):
        m[764]=key
        m[20]=(m[20]+1)%256
        return run(labels['sync'])
    run(labels['sync'])
    assert m[559]==34 and m[560:562]==[0,115] and m[756]==120
    assert m[0xd208]==120
    expected=defaultdict(list)
    rate=clock/(114*lines)
    for t,v,n,vel in events():
        last=round(t*rate)
        expected[last].append((v,n,vel))
    voices={}
    peak=0
    for f in range(last+1):
        peak=max(peak,step())
        for v,n,vel in expected[f]:
            if vel:
                voices[v]=n
            else:
                assert voices.pop(v)==n
        for v in (0,4):
            p=0xd200+v
            assert m[p+1]==0
            assert bool(m[p+3]&15)==(v in voices),(f,v)
            if v in voices:
                assert m[p+3]&240==160
                pitch=voices[v]
                hz=clock/(2*(7+m[p]+256*m[p+2]))
                assert abs(hz/(440*2**((pitch-69)/12))-1)<.001
                tile=0x7808+8*row(pitch)
                assert m[tile:tile+8]==m[0x7a20:0x7a28]
    assert m[labels['done']]==1 and not voices
    for _ in range(2):
        step(12)
        for i in range(100):
            step()
            if m[0xd207]:
                break
        assert m[0xd207]
    m[764]=28
    m[20]=(m[20]+1)%256
    run(0x1234)
    assert all(m[x]==10+i for i,x in enumerate(saved))
    assert cpu.sp==255 and not any(m[0xd201:0xd208:2]) and m[0xd208]==0
    print(['PAL','NTSC'][standard],last,round(last/rate,3),'seconds, max cycles',peak,'PASS')
