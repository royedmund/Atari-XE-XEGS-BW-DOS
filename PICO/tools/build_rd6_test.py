"""Build a short channel 1 and 10 listening test without resets or patch changes."""
from pathlib import Path
import struct
import sys


def build():
    track = bytearray()
    for beat in range(32):
        note = (60, 64, 67, 72, 69, 67, 64, 62)[beat % 8]
        drum = 36 if beat % 2 == 0 else 38
        track.extend((0, 0x90, note, 72, 0, 0x99, drum, 100,
                      12, 0x89, drum, 0, 84, 0x80, note, 0))
    track.extend((0, 0xff, 0x2f, 0))
    return struct.pack('>4sIHHH4sI', b'MThd', 6, 0, 1, 96, b'MTrk', len(track)) + track


if __name__ == '__main__':
    Path(sys.argv[1]).write_bytes(build())
