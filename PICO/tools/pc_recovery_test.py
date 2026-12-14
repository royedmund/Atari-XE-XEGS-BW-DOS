"""V0.5.4 live D4 pre-install cancellation/timeout test. NEVER sends END or HDINSTALL."""
import argparse
import time
import zlib
from hd_patch import encode
from bwdos_write import Writer
from pc_hd import volume
from pc_upload import exchange
from pc_sync import status as sync_status

TEST_NAME="RCVTEST.BIN"
PAYLOAD=b"PicoSIO pre-install recovery probe\r\n"*16
QUIET_SECONDS=12
SAFE_HD=(b"HD IDLE",b"HD APPLIED",b"HD ROLLEDBACK")

def ready(port,expected_hd=None):
    hd=exchange(port,"HDSTATUS",None)
    if hd not in SAFE_HD or (expected_hd is not None and hd!=expected_hd):
        raise RuntimeError("Unexpected HDSTATUS: "+repr(hd))
    if sync_status(port)!=b"SYNC READY":
        raise RuntimeError("Launch PCSYNC.XEX and keep Atari in READY maintenance mode.")
    exchange(port,"HDCAPS",b"HD D4 STAGED")
    exchange(port,"HDLOCKCAP",b"HD LOCK HANDOFF")
    return hd

def partial(port,data):
    # Deliberately transmit only the first block of an otherwise valid patch.
    # No caller in this utility sends END or HDINSTALL.
    if len(data)<672:raise ValueError("Invalid recovery probe patch")
    exchange(port,f"PUT HDPATCH HDWRITE.PND {len(data)} {zlib.crc32(data):08X}")
    exchange(port,"DATA 0 "+data[:128].hex())

def trial(port,mode,expected_hd,report=print,sleep=time.sleep):
    ready(port,expected_hd)
    # Construct a real, valid patch in RAM. Reject name collisions; never replace.
    with volume(port,4,handoff=True) as original:
        if original.ss!=256:raise ValueError("D4 must be a PICOHD 256-byte-sector volume")
        if any(e.name==TEST_NAME for e in original.resolve([])):
            raise FileExistsError("D4 already contains "+TEST_NAME+"; do not overwrite it")
        writer=Writer(original)
        writer.add([],TEST_NAME,PAYLOAD)
        delta=writer.delta()
        data=encode(original.sectors,original.sector(1),delta)
        before={n:old for n,(old,new) in delta.items()}
        geometry=(original.sectors,original.ss)
        partial(port,data)
    report(f"{mode}: partial stage accepted (128/{len(data)} bytes); no END sent.")
    if mode=="timeout":
        # Do not send any serial command during the inactivity window.
        # Firmware timeout is ten seconds; give it a two-second margin.
        sleep(QUIET_SECONDS)
    elif mode=="abort":
        exchange(port,"ABORT")
    else:
        raise ValueError("Unsupported test mode")
    # No ABORT before the timeout check: opening a fresh session must work
    # because firmware itself released the previous active upload.
    ready(port,expected_hd)
    with volume(port,4) as current:
        if (current.sectors,current.ss)!=geometry:raise RuntimeError("Geometry changed")
        for n,old in before.items():
            if current.sector(n)!=old:raise RuntimeError(f"Sector {n} changed unexpectedly")
        if any(e.name==TEST_NAME for e in current.resolve([])):
            raise RuntimeError("Recovery probe file unexpectedly exists")
        Writer(current) # recheck allocation graph; no writes
    report(f"PASS {mode.upper()}: {len(before)} candidate sectors unchanged; allocation graph valid; probe absent.")
    ready(port,expected_hd)

def run(port,report=print,sleep=time.sleep):
    exchange(port,"PING",b"PICO-PC 2")
    exchange(port,"INFO",b"FW 0.5.4")
    baseline=ready(port)
    report("Initial status: "+baseline.decode()+" / SYNC READY")
    # A successful second PUT proves the timed-out temporary file was removed.
    # A third PUT similarly checks explicit ABORT cleanup. All three are partial.
    for mode in ("timeout","abort","abort"):
        trial(port,mode,baseline,report,sleep)
    report("PASS: timeout and explicit ABORT permit new staging sessions; D4 candidate sectors unchanged.")
    report("Press SELECT on Atari now, then check SYNC OFF and normal DOS directory access.")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("port")
    p.add_argument("--confirm-backup",action="store_true",help="Confirm verified backup of disposable D4, exclusive PC connection and all Atari files closed")
    a=p.parse_args()
    if not a.confirm_backup:p.error("A verified backup and disposable D4 are mandatory; pass --confirm-backup")
    import serial
    try:
        with serial.Serial(a.port,115200,timeout=5,write_timeout=5,xonxoff=False,rtscts=False,dsrdtr=False) as port:
            run(port)
    except (Exception,KeyboardInterrupt) as e:
        print(f"TEST STOPPED: {e}")
        print("Do not blindly retry or reset. Check HDSTATUS/SYNCSTATUS with File Manager closed. Preserve backups and any journal.")
        return 1
    return 0
if __name__=="__main__":raise SystemExit(main())
