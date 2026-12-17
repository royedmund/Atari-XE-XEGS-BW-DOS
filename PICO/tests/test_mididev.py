"""Validate registry, profile ABI and real generated client instructions."""
from test_pico_bus import MPU,run
from build_mididev import BASE,BUF,CH,SCREEN,KEYS,build
from midi_profiles import load,match,record,generate,HEADER,ROOT
import json,struct,tempfile
from pathlib import Path


def test():
    profiles=load()
    assert HEADER.read_text()==generate(profiles)
    assert [i['id'] for i in profiles.values()]==list(range(1,9))
    raw=bytes.fromhex('F0 7E 10 06 02 41 41 02 00 00 00 03 00 00 F7')
    assert match(profiles,raw)==profiles['GAIA']
    for offset,value in [(2,32),(5,67),(6,66),(8,1),(14,0)]:
        bad=bytearray(raw)
        bad[offset]=value
        assert match(profiles,bad) is None
    with tempfile.TemporaryDirectory() as tmp:
        for f in (ROOT/'devices').glob('*.json'):
            (Path(tmp)/f.name).write_bytes(f.read_bytes())
        p=Path(tmp)/'RD6.json'
        for changes in ({'id':1},{'manufacturer_hex':'00 20'},{'sysex':{'policy':'write'}}):
            p.write_text(json.dumps(dict(profiles['RD6'],**changes)))
            try:load(Path(tmp))
            except ValueError:pass
            else:raise AssertionError(changes)
    cpu=MPU()
    m=cpu.memory
    data,labels=build()
    pos=2
    while pos<len(data):
        start,end=struct.unpack_from('<HH',data,pos)
        pos+=4
        m[start:end+1]=data[pos:pos+end-start+1]
        pos+=end-start+1
    cpu.pc=0x1000
    m[0x1000:0x1003]=[32,0,BASE>>8]
    active=0
    mode='ok'
    def response(cmd,op,aux,n,t):
        nonlocal active
        assert cmd==108 and n==76 and op in (0,15,16)
        if mode=='nak':return None
        b=bytearray(76)
        b[:5]=b'GSH!\1'
        b[5]=3
        b[7]=op or 15
        b[8]=59
        b[10]=1
        b[68]=255
        if op==16:
            if aux:active=0 if aux==127 else aux
        elif op==15:
            b[5]=2
            b[8]=0
            return b
        else:
            active=1 if mode=='ok' else 0
            b[68]=16
            if not active:
                b[15]=3
                b[22:39]=bytes.fromhex('F0 7E 10 06 02 00 20 6B 01 02 03 04 05 06 07 08 F7')
        if active:b[10:68]=record(next(d for d in profiles.values() if d['id']==active))
        return b
    def tick(key=255):
        m[CH]=key
        run(cpu,labels['frame_wait'],response)
        m[20]=(m[20]+1)&255
        run(cpu,labels['main'],response)
    def line(row):return ''.join(chr((v&127)+32) for v in m[SCREEN+40*row:SCREEN+40*(row+1)])
    tick()
    for k,d in zip(KEYS,profiles.values()):
        tick(k)
        assert line(18)[1:39].strip()==" ".join(d["capabilities"]).upper(),line(18)
        if d['id']==8:assert line(15)[11:39].strip()==''
        assert active==d['id'] and d['label'] in line(13) and d['sysex']['protocol'] in line(14),line(13)
    tick(18)
    assert not active and 'SELECT A NUMBER' in line(20)
    for mode in ('ok','unknown','nak'):
        tick(12)
        for _ in range(7):tick()
        if mode=='unknown':assert 'F0 7E 10' in line(18) and '08 F7' in line(19)
        assert {'ok':'PROFILE ACTIVE','unknown':'UNKNOWN DEVICE','nak':'CHECK SIO'}[mode] in line(20),line(20)
    print('PASS eight profiles, selector, identity, unknown, NAK, validation')


if __name__=='__main__':test()
