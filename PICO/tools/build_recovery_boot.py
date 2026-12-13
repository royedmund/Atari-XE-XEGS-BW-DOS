#!/usr/bin/env python3
"""Build a protected, single-density BW-DOS recovery disk with PICOUPD.XEX.
Requires the local v001 source-and-tools package. Does not alter its input.
"""
import argparse
import hashlib
from pathlib import Path
from build_picohd import Reader, require, u16, u24, w16, w24, name83

MASTER = "43d560141bcf2ddc0ab867886b79df9303db0f8a"
UPDATERS = {"0c885a1486803c9778a7db17ba4754400b4bd0b30f416c864a06c22c8f2baa9f", "d25f7f43865ede82f6b91e7fe79e8724950220cc88d3014090aa1183bd6dc467"}

def build(raw, xex):
    require(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==MASTER,
            "Expected original DISKS/BOOT.ATR; input not modified")
    require(hashlib.sha256(xex).hexdigest() in UPDATERS,
            "Expected approved BW PICOUPD.XEX v0.1 or v0.2")
    r=Reader(raw).inspect()
    require(r.ss==128 and r.n==720 and r.maps==1 and raw[15]&1,
            "Expected protected single-density master")
    require(("PICOUPD.XEX",) not in r.paths, "Updater already present")
    out=bytearray(raw)
    def sector(n):
        return memoryview(out)[16+(n-1)*128:16+n*128]
    boot=sector(1); bitmap=sector(4)
    rootmap=sector(u16(boot,9))
    require(u16(rootmap,0)==0 and u16(rootmap,2)==0, "Unexpected root map")
    root=sector(u16(rootmap,4))
    length=u24(root,3)
    require(length==115 and u16(rootmap,6)==0, "Unexpected root directory")
    count=(len(xex)+127)//128
    free=sorted(r.free)
    require(len(free)>=count+2 and count<=62, "Insufficient disk space")
    filemap=free[0]; data=free[1:1+count]; extra=free[1+count]
    mapbuf=sector(filemap);mapbuf[:]=bytes(128)
    for i,n in enumerate(data):
        w16(mapbuf,4+i*2,n)
        chunk=xex[i*128:(i+1)*128]
        sector(n)[:]=chunk.ljust(128,b"\0")
    directory=bytearray(root[:length])+bytearray(23)
    w24(directory,3,len(directory))
    directory[length]=8
    w16(directory,length+1,filemap)
    w24(directory,length+3,len(xex))
    directory[length+6:length+17]=name83("PICOUPD.XEX")
    root[:]=directory[:128]
    sector(extra)[:]=directory[128:].ljust(128,b"\0")
    w16(rootmap,6,extra)
    used={filemap,*data,extra}
    for n in used: bitmap[n//8]&=255^(128>>(n%8))
    left=sorted(r.free-used)
    w16(boot,13,len(left))
    w16(boot,18,left[0] if left else r.n-1)
    w16(boot,20,left[0] if left else r.n-1)
    boot[22:30]=b"BWUPD15 "
    boot[39]=(boot[39]+1)&255
    result=bytes(out)
    check=Reader(result).inspect()
    require(check.dirs==r.dirs and check.boot_map==r.boot_map, "Directory or loader changed")
    require(set(check.paths)==set(r.paths)|{("PICOUPD.XEX",)}, "Unexpected file inventory")
    require(all(check.paths[k]==v for k,v in r.paths.items()), "Original file changed")
    require(check.paths[("PICOUPD.XEX",)][0]==xex and check.free==r.free-used,
            "Updater or allocation readback mismatch")
    require(result[:16]==raw[:16] and result[144:400]==raw[144:400],
            "ATR header or boot loader sectors changed")
    return result, len(left)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("master",type=Path);p.add_argument("updater",type=Path)
    p.add_argument("output",type=Path);a=p.parse_args()
    require(not a.output.exists(),"Refusing to overwrite output")
    result,free=build(a.master.read_bytes(),a.updater.read_bytes())
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("xb") as f:f.write(result)
    require(a.output.read_bytes()==result,"Output readback mismatch")
    print(f"PASS {a.output}: {len(result)} bytes, BWUPD15, {free} free sectors, PICOUPD.XEX verified")
    print("SHA256",hashlib.sha256(result).hexdigest())

if __name__=="__main__":main()
