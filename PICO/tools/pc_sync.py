"""Optional PCSYNC install handshake; reboot ACK is not proof of OS boot."""
import time
from pc_upload import exchange
def status(port):
    return exchange(port,"SYNCSTATUS",None)
def install(port,notify=None,timeout=180):
    if status(port)!=b"SYNC READY":
        raise RuntimeError("PCSYNC is not ready. Pending transaction requires manual cold restart of both devices.")
    exchange(port,"HDINSTALL")
    end=time.monotonic()+timeout
    last=None
    previous=port.timeout
    try:
        port.timeout=max(30,previous or 0)
        while time.monotonic()<end:
            state=status(port)
            if state==b"SYNC REBOOT_ACK":return True
            if state in (b"SYNC RECOVERY",b"SYNC OFF",b"SYNC STALE"):
                raise RuntimeError("PCSYNC install not confirmed: "+state.decode("ascii","replace"))
            if not state:
                raise RuntimeError("PCSYNC status timeout. Outcome uncertain; check status before retrying or restarting.")
            if state not in (b"SYNC REQUESTED",b"SYNC APPLYING",b"SYNC INSTALLED"):
                raise RuntimeError("Unexpected PCSYNC status: "+repr(state))
            if notify and state!=last:notify(state.decode("ascii"))
            last=state
            time.sleep(0.5)
        raise RuntimeError("PCSYNC did not acknowledge reboot. Check status; do not assume success.")
    finally:port.timeout=previous
def main():
    import argparse,serial
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("port");p.add_argument("action",choices=["status","install"])
    a=p.parse_args()
    with serial.Serial(a.port,115200,timeout=5,write_timeout=5,rtscts=False,xonxoff=False,dsrdtr=False) as port:
        exchange(port,"PING",b"PICO-PC 2")
        if a.action=="status":print(status(port).decode("ascii","replace"))
        else:
            print("PCSYNC installation is for an accepted pending D4 transaction only.")
            install(port,print);print("Installation confirmed; Atari cold-start requested. Verify after boot.")
if __name__=="__main__":main()
