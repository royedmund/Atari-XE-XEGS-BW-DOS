"""Validate or modify a disposable ATR copy, never the input image."""
import argparse,pathlib,os
from bwdos_read import Volume
from bwdos_write import Writer
def load(path):
    data=pathlib.Path(path).read_bytes()
    if len(data)<400 or data[:2]!=b"\x96\x02":raise ValueError("Invalid ATR")
    ss=int.from_bytes(data[4:6],"little");paras=int.from_bytes(data[2:4]+data[6:8],"little")
    if ss not in (128,256) or len(data)!=16+paras*16 or (len(data)-400)%ss:raise ValueError("ATR geometry")
    total=3+(len(data)-400)//ss
    def offset(n):return 16+(n-1)*128 if n<=3 else 400+(n-4)*ss
    def read(n):return data[offset(n):offset(n)+(128 if n<=3 else ss)]
    return data,Volume(read,total,ss),offset
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("image");p.add_argument("--put");p.add_argument("--directory",default="");p.add_argument("--output");p.add_argument("--overwrite",action="store_true");a=p.parse_args()
    data,v,offset=load(a.image);w=Writer(v);print("Validated",w.validate(),"free sectors")
    if a.put:
        if not a.output:raise ValueError("Specify a new output ATR")
        source=pathlib.Path(a.put);w.add([x.upper() for x in a.directory.split(">") if x],source.name,source.read_bytes(),a.overwrite)
        result=bytearray(data)
        for n,(_,new) in w.delta().items():result[offset(n):offset(n)+len(new)]=new
        with open(a.output,"xb") as f:f.write(result);f.flush();os.fsync(f.fileno())
        print("Created",a.output)
if __name__=="__main__":main()
