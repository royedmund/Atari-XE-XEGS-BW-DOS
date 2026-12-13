"""Windows/PC uploader for the optional Pico UART1 maintenance service."""
import argparse
import pathlib
import re
import sys
import zlib

MAX_BYTES = 8388480
BLOCK = 128

def exchange(port, command, expected=b"OK"):
    port.write(command.encode("ascii") + b"\n")
    reply = port.readline().strip()
    if reply != expected:
        raise RuntimeError(f"{command.split()[0]}: {reply.decode('ascii', 'replace') or 'timeout'}")

def upload(port, path, name):
    name = name.upper()
    if not re.fullmatch(r"[A-Z][A-Z0-9]{0,7}(\.[A-Z0-9]{1,3})?", name) or name in {"SERPART.TMP", "XFERPART.TMP"}:
        raise ValueError("Use an Atari 8.3 filename starting with A-Z")
    with pathlib.Path(path).open("rb") as source:
        data = source.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("File exceeds upload limit")
    exchange(port, "PING", b"PICO-PC 1")
    started = False
    try:
        exchange(port, f"PUT {name} {len(data)} {zlib.crc32(data):08X}")
        started = True
        for pos in range(0, len(data), BLOCK):
            exchange(port, f"DATA {pos} {data[pos:pos+BLOCK].hex()}")
        exchange(port, "END")
        started = False
    except (Exception, KeyboardInterrupt):
        if started:
            try:
                exchange(port, "ABORT")
            except Exception:
                pass
        raise
    print(f"Uploaded {name}: {len(data)} bytes, CRC32 {zlib.crc32(data):08X}")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("port", help="Windows COM port, e.g. COM5")
    p.add_argument("file", nargs="?", help="file to upload; omit to probe")
    p.add_argument("--name", help="destination Atari 8.3 filename")
    args = p.parse_args()
    try:
        import serial
        with serial.Serial(args.port, 115200, timeout=5, write_timeout=5,
                           xonxoff=False, rtscts=False, dsrdtr=False) as port:
            if args.file:
                upload(port, args.file, args.name or pathlib.Path(args.file).name)
            else:
                exchange(port, "PING", b"PICO-PC 1")
                print("PICO-PC 1")
    except (Exception, KeyboardInterrupt) as error:
        print(f"Transfer failed: {error}; verify destination after an ambiguous END timeout.", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
