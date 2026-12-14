"""Stage a direct D4 file transaction for the next cold boot.
Do not access Atari drives from the moment staging begins until cold restart.
"""
import pathlib,tempfile
from bwdos_read import Volume
from bwdos_write import Writer
from pc_hd import volume
from pc_download import request,safe_name
from pc_upload import upload
from hd_patch import encode
def stage_files(port,drive,parts,files,overwrite=False,progress=None):
    if drive!=4:raise PermissionError("Only D4 experimental staging supported")
    if request(port,"HDCAPS")!=b"HD D4 STAGED":raise PermissionError("D4 experimental firmware unavailable")
    with volume(port,4) as original:
        if original.ss!=256:raise ValueError("Expected PICOHD 256-byte sectors")
        v=original;combined={}
        for p in files:
            p=pathlib.Path(p);w=Writer(v);w.add(parts,safe_name(p.name),p.read_bytes(),overwrite)
            for n,(_,new) in w.delta().items():combined[n]=new
            v=Volume(lambda n:combined[n] if n in combined else original.sector(n),original.sectors,original.ss)
        delta={n:(original.sector(n),b) for n,b in combined.items() if original.sector(n)!=b}
        if not delta:return False
        data=encode(original.sectors,original.sector(1),delta)
    with tempfile.TemporaryDirectory() as tmp:
        p=pathlib.Path(tmp)/"HDWRITE.PND";p.write_bytes(data)
        upload(port,p,p.name,"HDPATCH",False,progress)
    return True
