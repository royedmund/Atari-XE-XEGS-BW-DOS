"""Build REBOOT.XEX: Atari 8-bit OS cold start (COLDSV $E477)."""
import struct
from pathlib import Path
import sys
BASE=0x4000
COLDSV=0xE477
def build():
    return b"\xff\xff"+struct.pack("<HHBH",BASE,BASE+2,0x4c,COLDSV)+struct.pack("<HHH",0x02e0,0x02e1,BASE)
if __name__=="__main__":
    output=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).with_name("REBOOT.XEX")
    data=build()
    assert data.hex()=="ffff004002404c77e4e002e1020040"
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_bytes(data)
    print(output,len(data),"bytes")
