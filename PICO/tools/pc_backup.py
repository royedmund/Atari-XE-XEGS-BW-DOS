"""Backup a complete mounted Atari partition to a canonical ATR over serial."""
import argparse,hashlib,os,pathlib,tempfile
from pc_hd import volume
def backup(port,drive,destination,progress=None):
    target=pathlib.Path(destination)
    if target.exists():raise FileExistsError(target)
    stage=None
    try:
        with volume(port,drive) as v:
            size=384+(v.sectors-3)*v.ss
            paras=size//16
            h=bytearray(16);h[:2]=b"\x96\x02";h[2:4]=(paras&65535).to_bytes(2,"little");h[4:6]=v.ss.to_bytes(2,"little");h[6:8]=(paras>>16).to_bytes(2,"little")
            if drive==1:h[15]=1
            sha=hashlib.sha256(h)
            with tempfile.NamedTemporaryFile(dir=target.parent,prefix=".picosio-backup-",delete=False) as f:
                stage=pathlib.Path(f.name);f.write(h)
                for n in range(1,v.sectors+1):
                    data=v.sector(n);f.write(data);sha.update(data)
                    v.cache.pop(n,None)
                    if progress and (n%256==0 or n==v.sectors):progress(n,v.sectors)
                f.flush();os.fsync(f.fileno())
        os.link(stage,target);stage.unlink();stage=None
        return sha.hexdigest()
    finally:
        if stage is not None:stage.unlink(missing_ok=True)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("port");p.add_argument("drive",type=int,choices=[1,2,3,4,8]);p.add_argument("output");a=p.parse_args()
    import serial
    with serial.Serial(a.port,115200,timeout=5,write_timeout=5,rtscts=False,xonxoff=False,dsrdtr=False) as s:
        print("SHA256",backup(s,a.drive,a.output,lambda n,t:print(f"{n}/{t}",flush=True)))
if __name__=="__main__":main()
