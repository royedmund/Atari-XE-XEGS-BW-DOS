"""Serial read-only BW-DOS drive sessions, CRC-checked sectors."""
from contextlib import contextmanager
import os,pathlib,re,tempfile,zlib
from pc_download import request,safe_name
from pc_upload import exchange
from bwdos_read import Volume

@contextmanager
def volume(port,drive,*,handoff=False):
    if drive not in (1,2,3,4,8):raise ValueError("Unsupported drive")
    opened=False
    try:
        opened=True
        m=re.fullmatch(rb"GEOM (\d+) (128|256)",request(port,f"HDBEGIN {drive}"))
        if not m:raise RuntimeError("Invalid drive geometry")
        def read(n):
            r=re.fullmatch(rb"SECTOR ([0-9A-F]+) ([0-9A-F]{8})",request(port,f"HDREAD {n}"))
            if not r:raise RuntimeError("Invalid sector reply")
            b=bytes.fromhex(r[1].decode())
            if zlib.crc32(b)!=int(r[2],16):raise RuntimeError("Sector CRC mismatch")
            return b
        yield Volume(read,int(m[1]),int(m[2]))
        if not handoff:exchange(port,"HDEND")
        opened=False
    finally:
        if opened:
            try:exchange(port,"ABORT")
            except Exception:pass

def save_file(vol,entry,directory,overwrite=False,progress=None):
    name=safe_name(entry.name)
    target=pathlib.Path(directory)/name
    if target.exists() and not overwrite:raise FileExistsError(target)
    stage=None
    try:
        count=0
        with tempfile.NamedTemporaryFile(dir=directory,prefix=".picosio-",delete=False) as f:
            stage=pathlib.Path(f.name)
            for block in vol.file(entry):
                f.write(block);count+=len(block)
                if progress:progress(count,entry.size)
            if count!=entry.size:raise RuntimeError("Incomplete file")
            f.flush();os.fsync(f.fileno())
        if overwrite:os.replace(stage,target)
        else:os.link(stage,target);stage.unlink()
        stage=None
        return target
    finally:
        if stage is not None:stage.unlink(missing_ok=True)
