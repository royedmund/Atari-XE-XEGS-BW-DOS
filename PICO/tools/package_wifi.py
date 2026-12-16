"""Package only the Pico 2 W trial build, never a Pico 2 binary."""
from pathlib import Path
import sys,hashlib,struct

def package(data):
    tag=b'ATARISIO-W235'
    if not data or data.count(tag)!=1 or len(data)>1048576:
        raise ValueError('Expected one Pico 2 W firmware image')
    pos=data.index(tag)+len(tag)
    version=data[pos:pos+3]
    if len(version)!=3:raise ValueError('Missing version')
    data+=b'\xff'*(-len(data)%4096)
    return b'ATUP2350'+version+b'\x01'+struct.pack('<I',len(data))+hashlib.sha256(data).digest()+data

if __name__=='__main__':
    Path(sys.argv[2]).write_bytes(package(Path(sys.argv[1]).read_bytes()))
