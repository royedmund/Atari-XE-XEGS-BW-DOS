"""Opt-in V0.5.5 D4 armed-journal boot recovery commissioning (disposable SD only)."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
from bwdos_write import Writer
from hd_patch import encode
from pc_hd import volume
from pc_sync import status as sync_status
from pc_upload import exchange,upload

NAME="ROLLTEST.BIN"
PAYLOAD=b"V0.5.5 controlled boot rollback probe\r\n"*16
SAFE_HD=(b"HD IDLE",b"HD APPLIED",b"HD ROLLEDBACK")

def probe(port):
    exchange(port,"PING",b"PICO-PC 2")
    exchange(port,"INFO",b"FW 0.5.5")
    exchange(port,"HDTESTCAP",b"HD TEST D4 BOOT ROLLBACK")

def exclusive_write(path,data):
    with Path(path).open("xb") as f:
        f.write(data);f.flush();os.fsync(f.fileno())

def marker(path):
    return Path(str(path)+".armed")

def wait_armed(port,timeout=180):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        state=sync_status(port)
        if state==b"SYNC TEST_ARMED":
            exchange(port,"HDSTATUS",b"HD TEST_ARMED")
            return
        if state not in (b"SYNC REQUESTED",b"SYNC APPLYING"):
            raise RuntimeError("Unexpected rollback test status: "+repr(state))
        time.sleep(0.5)
    raise RuntimeError("No confirmed armed test; inspect status before restart")

def prepare(port,path):
    path=Path(path)
    if path.exists() or marker(path).exists():
        raise FileExistsError("Choose a new snapshot filename")
    probe(port)
    if exchange(port,"HDSTATUS",None) not in SAFE_HD:
        raise RuntimeError("Unresolved HD transaction")
    exchange(port,"SYNCSTATUS",b"SYNC READY")
    exchange(port,"HDCAPS",b"HD D4 STAGED")
    exchange(port,"HDLOCKCAP",b"HD LOCK HANDOFF")
    with volume(port,4,handoff=True) as original:
        if original.ss!=256:raise ValueError("Expected D4 PICOHD 256-byte sectors")
        if any(e.name==NAME for e in original.resolve([])):
            raise FileExistsError("Probe already exists; do not overwrite")
        w=Writer(original)
        w.add([],NAME,PAYLOAD)
        delta=w.delta()
        if len(delta)<2 or 1 not in delta or delta[1][0]==delta[1][1]:
            raise ValueError("Test needs a changed boot record and other sectors")
        data=encode(original.sectors,original.sector(1),delta)
        snapshot={"format":"PCROLL055","drive":4,"sectors":original.sectors,"ss":original.ss,
                  "probe":NAME,"before":{str(n):old.hex() for n,(old,new) in delta.items()},
                  "patch_sha256":hashlib.sha256(data).hexdigest()}
        saved=(json.dumps(snapshot,sort_keys=True,indent=2)+"\n").encode()
        # Snapshot must be durable before any PUT. No overwrite.
        exclusive_write(path,saved)
        with tempfile.TemporaryDirectory() as tmp:
            patch=Path(tmp)/"HDWRITE.PND";patch.write_bytes(data)
            previous=port.timeout
            try:
                port.timeout=max(60,previous or 0)
                upload(port,patch,patch.name,"HDPATCH",False)
            finally:port.timeout=previous
    exchange(port,"HDSTATUS",b"HD PENDING")
    exchange(port,"SYNCSTATUS",b"SYNC READY")
    exchange(port,"HDROLLTEST D4 CONFIRM")
    previous=port.timeout
    try:
        port.timeout=max(60,previous or 0)
        wait_armed(port)
    finally:port.timeout=previous
    exclusive_write(marker(path),hashlib.sha256(saved).hexdigest().encode()+b"\n")
    print("PASS ARM: one changed boot sector synchronised; armed journal retained.")
    print("HD TEST_ARMED / SYNC TEST_ARMED. Normal Atari SIO must remain locked.")
    print("Now power OFF Atari, restart Pico, and keep Atari OFF until verification.")

def verify(port,path):
    path=Path(path);saved=path.read_bytes()
    if marker(path).read_bytes().strip()!=hashlib.sha256(saved).hexdigest().encode():
        raise ValueError("Snapshot has no matching confirmed-armed marker")
    s=json.loads(saved)
    if (s.get("format"),s.get("drive"),s.get("ss"),s.get("probe"))!=("PCROLL055",4,256,NAME):
        raise ValueError("Invalid snapshot")
    before={int(n):bytes.fromhex(b) for n,b in s["before"].items()}
    if not 2<=len(before)<=512 or 1 not in before or any(
        not 1<=n<=s["sectors"] or n in (2,3) or len(b)!=(128 if n==1 else 256)
        for n,b in before.items()):
        raise ValueError("Invalid snapshot sector list")
    probe(port)
    exchange(port,"HDSTATUS",b"HD ROLLEDBACK")
    exchange(port,"SYNCSTATUS",b"SYNC OFF")
    with volume(port,4) as current:
        if (current.sectors,current.ss)!=(s["sectors"],256):raise ValueError("Geometry changed")
        for n,old in before.items():
            if current.sector(n)!=old:raise RuntimeError(f"Rollback differs at sector {n}")
        if any(e.name==NAME for e in current.resolve([])):
            raise RuntimeError("Rollback probe unexpectedly installed")
        Writer(current)
    exchange(port,"HDCAPS",b"HD D4 STAGED")
    print(f"PASS BOOT ROLLBACK: {len(before)} candidate sectors restored byte-for-byte.")
    print("PASS: probe absent; allocation graph valid; fresh staging capability available.")
    print("Keep snapshot and backup; now boot Atari and check normal DOS access.")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("port");p.add_argument("action",choices=["prepare","verify"])
    p.add_argument("snapshot")
    p.add_argument("--confirm-disposable",action="store_true",help="Confirm disposable SD copy, full verified backup and independent Pico power")
    a=p.parse_args()
    if not a.confirm_disposable:p.error("Use disposable media only; pass --confirm-disposable after checking full backup and power")
    import serial
    try:
        with serial.Serial(a.port,115200,timeout=5,write_timeout=5,xonxoff=False,rtscts=False,dsrdtr=False) as port:
            (prepare if a.action=="prepare" else verify)(port,a.snapshot)
    except (Exception,KeyboardInterrupt) as e:
        print(f"TEST STOPPED: {e}")
        print("Do not retry, downgrade, install or reset blindly. Preserve snapshot, backup and journal; inspect HDSTATUS and SYNCSTATUS.")
        return 1
    return 0
if __name__=="__main__":raise SystemExit(main())
