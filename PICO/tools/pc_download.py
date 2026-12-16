"""Protocol-2 extension: read-only remote directory and CRC-checked downloads."""
import pathlib
import re
import tempfile
import os
import zlib
from pc_upload import exchange, MAX_BYTES, BLOCK, upload, update_selection

def request(port, cmd):
    reply = exchange(port, cmd, None)
    if not reply or reply.startswith(b"ERR "):
        raise RuntimeError(f"{cmd}: {reply.decode('ascii','replace') or 'timeout'}")
    return reply

def safe_name(name):
    name = name.upper()
    if not re.fullmatch(r"[A-Z][A-Z0-9]{0,7}(\.[A-Z0-9]{1,3})?", name) or name in {"SERPART.TMP","SERPART.BAK","XFERPART.TMP"}:
        raise ValueError("Expected Atari 8.3 filename")
    # DOS/Windows device names must never be opened locally.
    if name.split(".")[0] in {"CON","PRN","AUX","NUL",*(f"COM{i}" for i in range(1,10)),*(f"LPT{i}" for i in range(1,10))}:
        raise ValueError("Reserved Windows device name")
    return name

def sd_area(destination):
    """GUI destination to fixed SD namespace; None means an Atari drive."""
    return {"SD TRANSFER":"TRANSFER","SD MIDI":"MIDI","SD UPDATE":"UPDATE"}.get(destination)

def area_prefix(area):
    if area=="TRANSFER":return ""
    if area=="MIDI":return "MIDI "
    raise ValueError("Unknown SD area")

def require_sd_area(port,area):
    if area=="TRANSFER":return
    area_prefix(area)
    if exchange(port,"SDCAPS",None)!=b"SD TRANSFER MIDI":
        raise RuntimeError("SD MIDI listing/download requires PicoSIO firmware 0.5.10 or later")

def listing(port,area="TRANSFER"):
    prefix=area_prefix(area)
    rows=[]
    for i in range(1024):
        reply=request(port,f"LIST {prefix}{i}")
        if reply==b"EOF":
            return rows
        m=re.fullmatch(rb"FILE ([A-Z0-9.]+) (\d+)",reply)
        if not m:raise RuntimeError("Invalid directory reply")
        name=m[1].decode()
        try:safe_name(name)
        except ValueError:continue
        if area=="MIDI" and not name.endswith(".MID"):raise RuntimeError("Unexpected non-MIDI directory entry")
        rows.append((name,int(m[2])))
    raise RuntimeError("Remote listing exceeds supported limit")

def download(port, name, directory, overwrite=False, progress=None, area="TRANSFER"):
    prefix=area_prefix(area)
    name=safe_name(name)
    if area=="MIDI" and not name.endswith(".MID"):raise ValueError("Expected an 8.3 .MID filename")
    directory=pathlib.Path(directory)
    target=directory/name
    if target.exists() and not overwrite:raise FileExistsError(target)
    stage=None;active=False
    try:
        active=True
        reply=request(port,f"GET {prefix}{name}")
        m=re.fullmatch(rb"SIZE (\d+)",reply)
        if not m or int(m[1])>MAX_BYTES:raise RuntimeError("Invalid download size")
        size=int(m[1]);crc=0;offset=0
        with tempfile.NamedTemporaryFile(dir=directory,prefix=".picosio-",delete=False) as f:
            stage=pathlib.Path(f.name)
            while offset<size:
                reply=request(port,f"READ {offset}")
                if not re.fullmatch(rb"DATA [0-9A-Fa-f]+",reply):raise RuntimeError("Invalid data block")
                block=bytes.fromhex(reply[5:].decode())
                if len(block)!=min(BLOCK,size-offset):raise RuntimeError("Invalid block length")
                f.write(block);crc=zlib.crc32(block,crc);offset+=len(block)
                if progress:progress(offset,size)
            f.flush();os.fsync(f.fileno())
        reply=request(port,"CLOSE");active=False
        if reply!=f"CRC {crc:08X}".encode():raise RuntimeError("Download CRC mismatch")
        if overwrite:os.replace(stage,target)
        else:
            # Exclusive destination: no accidental replacement on a race.
            os.link(stage,target);stage.unlink()
        stage=None
        return target
    finally:
        if active:
            try:exchange(port,"ABORT")
            except Exception:pass
        if stage is not None:stage.unlink(missing_ok=True)


def transfer_sd(port,names,direction,directory,overwrite,area,progress=None):
    """GUI SD operation. UPDATE is deliberately a fixed upload-only target."""
    directory=pathlib.Path(directory)
    if area=="UPDATE":
        if direction is None:return []
        if direction!="up":raise ValueError("SD UPDATE is upload-only")
        name=update_selection(names)
        upload(port,directory/names[0],name,area=area,overwrite=overwrite,progress=progress)
        return [(name,"Uploaded")]
    require_sd_area(port,area)
    for i,n in enumerate(names):
        def report(done,total):
            if progress:progress(i+done/max(total,1),len(names))
        if direction=="up":upload(port,directory/n,safe_name(n),area=area,overwrite=overwrite,progress=report)
        elif direction=="down":download(port,n,directory,overwrite=overwrite,progress=report,area=area)
        else:raise ValueError("Unknown transfer direction")
    return listing(port,area)
