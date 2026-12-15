"""Drive-bound pending transactions; immutable old/new sector images."""
import struct,zlib
MAGIC=b"PHDJ051\0";LIMIT=512;HDR=148;REC=524
MAGICS={2:b'PHDJ0572',3:b'PHDJ0573',4:MAGIC}
def encode(total,boot,delta,*,drive=4):
    if drive not in MAGICS:raise ValueError('Protected or unsupported drive')
    if len(boot)!=128 or not 1<=len(delta)<=LIMIT or 1 not in delta or delta[1][0]!=boot:
        raise ValueError("Patch requires 1..512 changed sectors including boot metadata")
    h=struct.pack("<8sII",MAGICS[drive],total,len(delta))+boot
    output=bytearray(h+struct.pack("<I",zlib.crc32(h)))
    for n,(old,new) in sorted(delta.items()):
        size=128 if n==1 else 256
        if not 1<=n<=total or n in (2,3) or len(old)!=size or len(new)!=size:
            raise ValueError("Invalid patch sector")
        if n==1 and any(a!=b and i not in (13,14,18,19,20,21,38) for i,(a,b) in enumerate(zip(old,new))):
            raise ValueError("Protected boot metadata")
        output+=struct.pack("<HHII",n,size,zlib.crc32(old),zlib.crc32(new))+old.ljust(256,b"\0")+new.ljust(256,b"\0")
    return bytes(output)
