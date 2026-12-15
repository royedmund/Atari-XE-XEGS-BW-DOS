"""Stage a direct D2-D4 file transaction for the next cold boot.
Do not access Atari drives from the moment staging begins until cold restart.
"""
import pathlib,tempfile,hashlib
from bwdos_read import Volume
from bwdos_write import Writer
from pc_hd import volume
from pc_download import request,safe_name
from pc_upload import upload,exchange
from hd_patch import encode
def writable_drives(cap):
    # Accept legacy D4 firmware and the new drive-list capability.
    words=cap.split()
    if len(words)<3 or words[0]!=b"HD" or words[-1]!=b"STAGED":return frozenset()
    if any(x not in (b"D2",b"D3",b"D4") for x in words[1:-1]):return frozenset()
    return frozenset(int(x[1:]) for x in words[1:-1])

def stage_files(port,drive,parts,files,overwrite=False,progress=None):
    if drive not in (2,3,4):raise PermissionError("Only D2-D4 experimental staging supported")
    if drive not in writable_drives(request(port,"HDCAPS")):raise PermissionError(f"D{drive} experimental firmware unavailable")
    if request(port,"HDLOCKCAP")!=b"HD LOCK HANDOFF":raise PermissionError("Update to V0.5.3 before staging writes")
    with volume(port,drive,handoff=True) as original:
        if original.ss!=256:raise ValueError("Expected PICOHD 256-byte sectors")
        v=original;combined={}
        for p in files:
            p=pathlib.Path(p);name=safe_name(p.name);payload=p.read_bytes()
            existing=next((e for e in v.resolve(parts) if e.name==name),None)
            # Identical explicit overwrites do not mutate the disk or trigger a reboot.
            if overwrite and existing and not existing.directory and existing.size==len(payload) and b"".join(v.file(existing))==payload:
                continue
            w=Writer(v);w.add(parts,name,payload,overwrite)
            for n,(_,new) in w.delta().items():combined[n]=new
            v=Volume(lambda n:combined[n] if n in combined else original.sector(n),original.sectors,original.ss)
        delta={n:(original.sector(n),b) for n,b in combined.items() if original.sector(n)!=b}
        if not delta:
            exchange(port,"HDEND");return False
        data=encode(original.sectors,original.sector(1),delta,drive=drive)
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"HDWRITE.PND";p.write_bytes(data)
            # PUT hands the read lock directly to the staging session.
            previous=port.timeout
            try:
                port.timeout=max(60,previous or 0)
                upload(port,p,p.name,"HDPATCH",False,progress)
            finally:
                port.timeout=previous
    if request(port,"HDSTATUS")!=b"HD PENDING":
        raise RuntimeError("Staging not confirmed. Check HDSTATUS before retrying.")
    return True

def verify_files(port,drive,parts,files):
    """After cold reboot compare installed files byte-for-byte, without writes."""
    if drive not in (1,2,3,4,8):raise ValueError("Unsupported drive")
    results=[]
    with volume(port,drive) as vol:
        entries={e.name:e for e in vol.resolve(parts)}
        for path in files:
            path=pathlib.Path(path);name=safe_name(path.name);expected=path.read_bytes()
            entry=entries.get(name)
            if entry is None or entry.directory:raise ValueError("Missing destination file: "+name)
            actual=b"".join(vol.file(entry))
            if expected!=actual:raise ValueError("Destination differs: "+name)
            results.append((name,len(actual),hashlib.sha256(actual).hexdigest()))
    return results

def main():
    import argparse,serial
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port")
    parser.add_argument("action",choices=["status","verify"])
    parser.add_argument("--drive",type=int,default=4)
    parser.add_argument("--directory",default="")
    parser.add_argument("files",nargs="*")
    args=parser.parse_intermixed_args()
    with serial.Serial(args.port,115200,timeout=5,write_timeout=5,rtscts=False,xonxoff=False,dsrdtr=False) as port:
        exchange(port,"PING",b"PICO-PC 2")
        status=request(port,"HDSTATUS").decode("ascii")
        print(status)
        if args.action=="verify":
            if not args.files:parser.error("verify needs local source files")
            if status in ("HD PENDING","HD RECOVERY"):raise RuntimeError("Cold restart or recovery required")
            for name,size,digest in verify_files(port,args.drive,[x.upper() for x in args.directory.split(">") if x],args.files):
                print(f"VERIFIED {name}: {size} bytes SHA256 {digest}")
if __name__=="__main__":main()
