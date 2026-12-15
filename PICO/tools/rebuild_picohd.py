#!/usr/bin/env python3
"""Build a NEW offline PICOHD v002 from a known-good, backed-up PICOHD1 image.
Never access serial, physical devices or SD cards. D3/D4 are copied verbatim.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import tempfile
from bwdos_read import Volume
from bwdos_write import Writer
from pc_download import safe_name
from build_atari_suite import build, xex, REBUILT

ROOT=Path(__file__).resolve().parents[2]
SIZE=16776592
N=65535
LABELS=("SYSTEM","DEV","MUSIC","WORK")
STARTUP=b"DOSDRIVE 1 DOS\x9bCD D2:>TOOLS\x9bD2:\x9b"
MARK=b"; PICOSIO TOOLS STARTUP\x9b"
MANDATORY=("MIDIPICO.XEX","ICET100.XEX")
def sha(b):return hashlib.sha256(b).hexdigest()
def split(raw):
    if len(raw)<512 or raw[:8]!=b"PICOHD1\0" or struct.unpack_from("<II",raw,8)!=(1,4) or any(raw[80:512]):
        raise ValueError("Invalid private PICOHD1 header")
    parts=[];end=512
    for i in range(4):
        off,n,flags,res=struct.unpack_from("<IIII",raw,16+i*16)
        if off!=(end+511)&~511 or n!=SIZE or flags!=int(i==0) or res or off+n>len(raw):
            raise ValueError("Unexpected PICOHD partition geometry")
        if any(raw[end:off]):raise ValueError("Nonzero interpartition padding")
        parts.append(raw[off:off+n]);end=off+n
    if end!=len(raw):raise ValueError("Unexpected trailing image bytes")
    return parts
def pack(parts):
    h=bytearray(512);h[:8]=b"PICOHD1\0";struct.pack_into("<II",h,8,1,4)
    out=bytearray(h)
    for i,p in enumerate(parts):
        if len(p)!=SIZE:raise ValueError("Unexpected partition size")
        out.extend(bytes((-len(out))%512));off=len(out)
        struct.pack_into("<IIII",out,16+i*16,off,len(p),int(i==0),0);out.extend(p)
    return bytes(out)
def offset(n):return 16+(n-1)*128 if n<=3 else 400+(n-4)*256
def volume(raw,i):
    if len(raw)!=SIZE or raw[:2]!=b"\x96\x02" or int.from_bytes(raw[4:6],"little")!=256:
        raise ValueError("Expected canonical maximum-size 256-byte ATR")
    paras=int.from_bytes(raw[2:4],"little")|(int.from_bytes(raw[6:8],"little")<<16)
    if paras*16!=len(raw)-16 or bool(raw[15]&1)!=bool(i==0):
        raise ValueError("ATR length/protection mismatch")
    return Volume(lambda n:raw[offset(n):offset(n)+(128 if n<=3 else 256)],N,256)
def apply(raw,w,i):
    out=bytearray(raw)
    for n,b in w.changes.items():out[offset(n):offset(n)+len(b)]=b
    result=bytes(out);Writer(volume(result,i)).validate()
    if result[:16]!=raw[:16] or result[144:400]!=raw[144:400]:
        raise ValueError("ATR header or boot code changed")
    return result
def contents(v,parts):
    return {e.name:b"".join(v.file(e)) for e in v.resolve(parts) if not e.directory}
def inventory(v,parts=()):
    out={}
    for e in v.resolve(parts):
        p=parts+(e.name,)
        if e.directory:out[p]=None;out.update(inventory(v,p))
        else:out[p]=sha(b"".join(v.file(e)))
    return out
def startup(old):
    if b"\r" in old or b"\n" in old or b"\0" in old:
        raise ValueError("STARTUP.BAT must use Atari ATASCII line endings")
    # Preserve existing startup commands; replace only our own prior suffix.
    if MARK in old:
        if not old.endswith(MARK+STARTUP):raise ValueError("Unexpected previous startup marker")
        old=old[:-len(MARK+STARTUP)]
    return old+(b"" if not old or old.endswith(b"\x9b") else b"\x9b")+MARK+STARTUP

def consolidate(raw,tools,extra=()):
    parts=split(raw);vols=[volume(p,i) for i,p in enumerate(parts)]
    for v in vols:Writer(v).validate()
    system,dev=vols[:2]
    root=contents(system,[])
    if "STARTUP.BAT" not in root:raise ValueError("Missing D1 STARTUP.BAT")
    if not {"DOS","MAN"}<={e.name for e in system.resolve([]) if e.directory}:raise ValueError("Missing system directories")
    oldtools=contents(dev,["TOOLS"]) # require the known existing TOOLS directory
    # Carry existing root-level XEX applications into TOOLS, without replacing
    # any newer same-name entry already in TOOLS. Leave original files alone.
    selected={name:(data,"carried from D2 root") for name,data in contents(dev,[]).items() if name.endswith(".XEX") and name not in oldtools}
    selected.update({name:(data,"carried from D2 TOOLS") for name,data in oldtools.items() if name.endswith(".XEX")})
    skipped=[]
    for source in extra:
        source=Path(source)
        # A directory is a discovery scan: report unsuitable candidates
        # without blocking valid applications. Explicit files remain strict.
        explicit=source.is_file()
        candidates=[source] if explicit else sorted(source.iterdir())
        if explicit and source.suffix.upper()!=".XEX":
            raise ValueError(f"Expected an XEX file: {source}")
        for p in candidates:
            if not p.is_file() or p.suffix.upper()!=".XEX":continue
            try:
                name=safe_name(p.name)
            except ValueError as e:
                if explicit:raise ValueError(f"{p.name}: {e}") from e
                skipped.append({"file":str(p),"reason":str(e)})
                print(f"SKIP {p.name}: {e}",flush=True)
                continue
            # Rebuilt names cannot be displaced by stale local binaries.
            if name in REBUILT:continue
            data=p.read_bytes()
            try:xex(data)
            except ValueError as e:
                if explicit:raise ValueError(f"{p.name}: {e}") from e
                skipped.append({"file":str(p),"reason":str(e)})
                print(f"SKIP {p.name}: {e}",flush=True)
                continue
            selected[name]=(data,"operator supplied "+p.name)
    # Current tracked builds always take precedence over historical copies.
    for name in REBUILT:selected[name]=((tools/name).read_bytes(),"current suite")
    missing=[name for name in MANDATORY if name not in selected]
    if missing:raise ValueError("Missing legacy applications: "+", ".join(missing)+"; supply --extra-tools containing tested binaries")
    for name,(data,_) in selected.items():safe_name(name);xex(data)
    original_system=inventory(system);original_dev=inventory(dev)
    w=Writer(system);newstart=startup(root["STARTUP.BAT"])
    if newstart!=root["STARTUP.BAT"]:w.add([],"STARTUP.BAT",newstart,overwrite=True)
    parts[0]=apply(parts[0],w,0)
    w=Writer(dev)
    for name,(data,_) in sorted(selected.items()):
        if oldtools.get(name)!=data:w.add(["TOOLS"],name,data,overwrite=name in oldtools)
    parts[1]=apply(parts[1],w,1)
    sys2,dev2=volume(parts[0],0),volume(parts[1],1)
    expected_system=dict(original_system);expected_system[("STARTUP.BAT",)]=sha(newstart)
    expected_dev=dict(original_dev);expected_dev.update({("TOOLS",name):sha(data) for name,(data,_) in selected.items()})
    if inventory(sys2)!=expected_system or inventory(dev2)!=expected_dev:raise ValueError("File inventory/readback mismatch")
    out=pack(parts)
    if split(out)!=parts:raise ValueError("Packed image readback mismatch")
    info={"source_sha256":sha(raw),"image_sha256":sha(out),"image_bytes":len(out),
          "startup_atascii":newstart.decode("latin1").replace("\x9b","\n"),
          "partitions":[{"drive":f"D{i+1}","file":label+".ATR","volume":volume(p,i).volume,
                         "bytes":len(p),"sha256":sha(p),"free_sectors":volume(p,i).free,
                         "write_protected":i==0} for i,(label,p) in enumerate(zip(LABELS,parts))],
          "tools":{name:{"bytes":len(data),"sha256":sha(data),"source":src}
                   for name,(data,src) in sorted(selected.items())},
          "skipped_extra_tools":skipped,
          "midi_library":"SD FAT32 /MIDI (not embedded or copied)",
          "validation":"host allocation, inventory, byte readback; physical boot pending"}
    return out,parts,info

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("base",type=Path,help="local OFFLINE copy of working PICOHD.IMG")
    p.add_argument("output",type=Path,help="fresh local staging directory")
    p.add_argument("--extra-tools",type=Path,action="append",default=[],help="tested legacy/terminal XEX file or directory; repeat if necessary")
    p.add_argument("--tools",type=Path,help="already rebuilt current suite (otherwise build from source)")
    a=p.parse_args()
    if a.output.exists():p.error("Choose a new staging directory")
    # No implicit deployment, no overwrite of input/output. Work in temporary
    # sibling directory; publish only after all checks and full readback.
    source=a.base.resolve()
    if source.name.upper()!="PICOHD.IMG":p.error("Expected a local backed-up PICOHD.IMG")
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".picohd-",dir=a.output.parent) as td:
        stage=Path(td)/"candidate";stage.mkdir()
        tools=a.tools.resolve() if a.tools else Path(td)/"tools"
        if not a.tools:build(tools)
        raw=source.read_bytes();out,parts,info=consolidate(raw,tools,a.extra_tools)
        (stage/"partitions").mkdir()
        (stage/"PICOHD.IMG").write_bytes(out)
        for label,data in zip(LABELS,parts):(stage/"partitions"/(label+".ATR")).write_bytes(data)
        (stage/"MANIFEST.json").write_text(json.dumps(info,indent=2)+"\n",encoding="utf-8")
        if sha((stage/"PICOHD.IMG").read_bytes())!=info["image_sha256"]:raise ValueError("Disk readback failed")
        for entry in info["partitions"]:
            if sha((stage/"partitions"/entry["file"]).read_bytes())!=entry["sha256"]:raise ValueError("Partition readback failed")
        if sha(source.read_bytes())!=info["source_sha256"]:raise ValueError("Base changed during build")
        if a.output.exists():raise FileExistsError(a.output)
        stage.rename(a.output)
    print(json.dumps(info,indent=2))
    print("PASS offline image, partitions and installed tools verified. Test on spare media before deployment.")
if __name__=="__main__":main()
