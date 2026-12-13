#!/usr/bin/env python3
"""Package the post-link updater BIN; no third-party packages required."""
import argparse
import hashlib
import pathlib
import struct

TAG = b"ATARISIO-RP23"
MAX_IMAGE = 256 * 1024

def package(data):
    if not data or len(data) > MAX_IMAGE or data.count(TAG) != 1:
        raise ValueError("Not a supported Atari updater BIN (size/project marker)")
    pos = data.index(TAG) + len(TAG)
    version = data[pos:pos+3]
    if len(version) != 3:
        raise ValueError("Incomplete version marker")
    data += b"\xff" * (-len(data) % 4096)
    return b"ATUP2350" + version + b"\x01" + struct.pack("<I",len(data)) + hashlib.sha256(data).digest() + data

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("bin",type=pathlib.Path)
    p.add_argument("output",type=pathlib.Path)
    args=p.parse_args()
    blob=package(args.bin.read_bytes())
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_bytes(blob)
    print("Version %d.%d.%d; %d bytes; SHA256 %s" % (*blob[8:11],len(blob)-48,blob[16:48].hex()))

if __name__ == "__main__":
    main()
