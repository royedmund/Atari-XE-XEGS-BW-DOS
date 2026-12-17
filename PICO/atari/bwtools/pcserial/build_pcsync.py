"""PCSYNC uses the shared IP display with an explicit W toggle for sharing."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"tools"))
from build_wifisync import build as build_sync

def build():
    return build_sync(manual=True)

if __name__=="__main__":
    out=Path(sys.argv[1] if len(sys.argv)>1 else "PCSYNC.XEX")
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_bytes(build())
    print(out,out.stat().st_size)
