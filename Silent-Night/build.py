"""Build a standalone Atari DOS binary from the Silent Night score."""
from pathlib import Path
from struct import pack, unpack
import re
from py65.assembler import Assembler
from py65.devices.mpu6502 import MPU
from tree import art

# CPU Hz, scan lines per frame, stream base
SYSTEMS = [(1773447,312,0x4800),(1789773,262,0x5e00)]
BASE=0x4000

from score import events, row

def convert(clock,lines):
    # Round absolute times, not deltas, to prevent cumulative drift.
    rate=clock/(114*lines)
    out=bytearray()
    for time,voice,pitch,velocity in events():
        frame=round(time*rate)
        hz=440*2**((pitch-69)/12)
        period=round(clock/(2*hz))-7
        control=0xa0+min(12,3+velocity//12) if velocity else 0
        last_byte=15+8*row(pitch)
        out.extend(pack('<HBHBB',frame,voice,period,control,last_byte))
    return out+pack('<HB',frame,255)

def assemble(font):
    """Two passes over py65 single instructions. Labels may have +N offsets."""
    asm=Assembler(MPU())
    symbols={}
    def caption(s):
        assert len(s)<=40 and all(48<=ord(c)<=95 or c==' ' for c in s)
        return bytes(ord(c)-32 for c in s.center(40))
    data=dict(frame=bytes(1),high=bytes(1),done=bytes(1),whenhi=bytes(1),
              whenlo=bytes(1),level=bytes(5),
              palette=bytes.fromhex('c8 1e 84 38 00'),
              colours=bytes.fromhex('38 4a 6a 2c 3a 4c 68 2a'),
              tiles=font[66*8:67*8]+font[68*8:69*8],
              playing=caption('SILENT NIGHT   RETURN REPLAY  ESC EXIT'),
              merry=caption('MERRY CHRISTMAS   RETURN TO REPLAY'))
    for final in (False,True):
        out=bytearray()
        for line in Path('player.asm').read_text().splitlines():
            line=line.split(';')[0].strip()
            if not line:
                continue
            pc=BASE+len(out)
            if line.endswith(':'):
                symbols[line[:-1]]=pc
                continue
            match=re.fullmatch(r'(\w+) (\w+)(?:\+(\d+))?(,[xy])?',line)
            if match:
                op,name,offset,index=match.groups()
                addr=(symbols[name] if final else BASE)+int(offset or 0)
                if final and op.startswith('b'):
                    assert -128<=addr-pc-2<=127,line
                line=f'{op} ${addr:04x}'+(index or '')
            out.extend(asm.assemble(line,pc))
        for key,block in data.items():
            symbols[key]=BASE+len(out)
            out.extend(block)
    return out,symbols

def build():
    dl,scene,font=art()
    code,labels=assemble(font)
    chunks=[(BASE,code)]+[(base,convert(hz,lines)) for hz,lines,base in SYSTEMS]
    chunks.extend([(0x7300,dl),(0x7400,scene),(0x7800,font)])
    for (addr,block),(limit,_) in zip(chunks,chunks[1:]):
        assert addr+len(block)<=limit,'Segments overlap'
    chunks.append((0x02e0,pack('<H',BASE)))
    binary=b'\xff\xff'+b''.join(pack('<HH',a,a+len(b)-1)+b for a,b in chunks)
    Path('CAROL.COM').write_bytes(binary)
    return labels

if __name__=='__main__':
    build()
    print('CAROL.COM',Path('CAROL.COM').stat().st_size,'bytes')
