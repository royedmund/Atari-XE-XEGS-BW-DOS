"""PicoSIO Manager CLI — Wi-Fi deployment (protocol 2)."""
import argparse
import hashlib
import pathlib
import re
import struct
import sys
import time
import zlib

MAX_BYTES = 8388480
BLOCK = 128

def exchange(port, command, expected=b"OK"):
    # PING is side-effect-free, and ERR FRAME explicitly rejects a frame.
    # Retry only
    # this exact handshake response, on the same connection. Never retry
    # PUT/DATA/END/HDINSTALL or ambiguous timeouts automatically.
    attempts = 3 if command == "PING" and expected == b"PICO-PC 2" else 1
    for attempt in range(attempts):
        port.write(command.encode("ascii") + b"\n")
        reply = port.readline().strip()
        if reply != b"ERR FRAME" or attempt + 1 == attempts:
            break
        time.sleep(0.05)
    if expected is not None and reply != expected:
        if command.startswith(("PUT UPDATE ", "PUTR UPDATE ")) and (reply==b"ERR STAGE" or reply.startswith(b"ERR STAGE FATFS ")):
            reason = "Could not create UPDATE/SERPART.TMP. A previous partial upload may still exist."
            if reply.startswith(b"ERR STAGE FATFS "):
                reason = {
                    b"1": "SD card I/O error. Back up and check the card before retrying.",
                    b"5": "Check that UPDATE exists on the physical SD card.",
                    b"7": "Access denied. Check the UPDATE folder and free space.",
                    b"8": "All staging names are occupied. Back up the temporary files.",
                    b"10": "The SD card is write protected.",
                    b"16": "SD file locked. Close other sessions.",
                    b"18": "Too many files open on the Pico.",
                }.get(reply.split()[3] if len(reply.split())>3 else b"", "The Pico reported an SD filesystem error.")
            raise RuntimeError(f"{command.split()[0]}: {reply.decode('ascii','replace')}\n{reason}\n"
                               "Exit sharing and power down before inspecting the physical SD card. "
                               "Keep ATARISIO.UPD and SERPART.BAK intact.")
        raise RuntimeError(f"{command.split()[0]}: {reply.decode('ascii', 'replace') or 'timeout'}")
    return reply

def check_package(data, installed):
    if len(data)<48 or data[:8]!=b"ATUP2350" or data[11]!=1:
        raise ValueError("Not an Atari RP2350 update package")
    size=struct.unpack_from("<I",data,12)[0]
    body=data[48:]
    if not size or size>1048576 or size%4096 or size!=len(body) or hashlib.sha256(body).digest()!=data[16:48]:
        raise ValueError("Invalid package size or SHA256")
    tag=b"ATARISIO-W235"
    if body.count(tag)!=1 or body[body.index(tag)+len(tag):body.index(tag)+len(tag)+3]!=data[8:11]:
        raise ValueError("Invalid embedded project/version marker")
    if tuple(data[8:11])<=installed:
        raise ValueError("Update version must exceed running firmware")
    return tuple(data[8:11])

def update_selection(names):
    """The GUI permits exactly one firmware package, never arbitrary SD paths."""
    if len(names)!=1 or names[0].upper()!="ATARISIO.UPD":
        raise ValueError("Select exactly one ATARISIO.UPD firmware package")
    return "ATARISIO.UPD"

def require_pcsync(port):
    if exchange(port,"SYNCSTATUS",None)!=b"SYNC READY":
        raise RuntimeError("Firmware upload requires PCSYNC. Run D2:>COMMS>PCSYNC on the Atari, wait for READY and keep it running. For Wi-Fi press W in PCSYNC.")

def upload(port, path, name, area="TRANSFER", overwrite=False, progress=None):
    name = name.upper()
    if not re.fullmatch(r"[A-Z][A-Z0-9]{0,7}(\.[A-Z0-9]{1,3})?", name) or name in {"SERPART.TMP", "SERPART.BAK", "XFERPART.TMP"}:
        raise ValueError("Use an Atari 8.3 filename starting with A-Z")
    if area not in {"TRANSFER","MIDI","UPDATE","HDPATCH"}:
        raise ValueError("Unknown destination")
    if area=="HDPATCH" and (name!="HDWRITE.PND" or overwrite):
        raise ValueError("D4 patch must be staged without overwrite")
    with pathlib.Path(path).open("rb") as source:
        data=source.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES:
        raise ValueError("File exceeds upload limit")
    if area=="MIDI" and (not name.endswith(".MID") or len(data)<14 or data[:4]!=b"MThd"):
        raise ValueError("Expected an 8.3 .MID Standard MIDI File")
    exchange(port,"PING",b"PICO-PC 2")
    if area=="UPDATE":
        if name!="ATARISIO.UPD":
            raise ValueError("Update destination must be ATARISIO.UPD")
        response=exchange(port,"INFO",None)
        match=re.fullmatch(rb"FW (\d+)\.(\d+)\.(\d+)",response)
        if not match:
            raise RuntimeError("Cannot establish installed firmware version")
        version=check_package(data,tuple(map(int,match.groups())))
        require_pcsync(port)
        next_check=time.monotonic()+1
        print("Validated update %d.%d.%d (upload only, no flash)" % version)
    started=False
    try:
        exchange(port,f"{'PUTR' if overwrite else 'PUT'} {area} {name} {len(data)} {zlib.crc32(data):08X}")
        started=True
        for pos in range(0,len(data),BLOCK):
            if area=="UPDATE" and time.monotonic()>=next_check:
                require_pcsync(port)
                next_check=time.monotonic()+1
            block=data[pos:pos+BLOCK]
            exchange(port,f"DATA {pos} {block.hex()}")
            if progress:
                progress(pos+len(block),len(data))
        if area=="UPDATE":require_pcsync(port)
        exchange(port,"END")
        started=False
    except (Exception,KeyboardInterrupt):
        if started:
            try:
                exchange(port,"ABORT")
            except Exception:
                pass
        raise
    print(f"Uploaded /{area}/{name}: {len(data)} bytes, CRC32 {zlib.crc32(data):08X}")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("ip",help="Pico private IPv4 address")
    p.add_argument("file",nargs="?",help="file to upload; omit to probe")
    p.add_argument("--name",help="destination Atari 8.3 filename")
    p.add_argument("--area",choices=["TRANSFER","MIDI","UPDATE"],default="TRANSFER")
    p.add_argument("--overwrite",action="store_true",help="explicitly replace existing file")
    args=p.parse_args()
    try:
        from wifi_port import WifiPort
        with WifiPort(args.ip) as port:
            if args.file:
                name=args.name or ("ATARISIO.UPD" if args.area=="UPDATE" else pathlib.Path(args.file).name)
                last=[-1]
                def progress(done,total):
                    percent=done*100//total
                    if percent//10!=last[0]:
                        last[0]=percent//10
                        print(f"{percent}% ({done}/{total})",flush=True)
                upload(port,args.file,name,args.area,args.overwrite,progress)
            else:
                exchange(port,"PING",b"PICO-PC 2")
                print("PICO-PC 2; "+exchange(port,"INFO",None).decode("ascii"))
    except (Exception,KeyboardInterrupt) as error:
        print(f"Transfer failed: {error}; verify destination after ambiguous END timeout.",file=sys.stderr)
        return 1
    return 0

if __name__=="__main__":
    raise SystemExit(main())
