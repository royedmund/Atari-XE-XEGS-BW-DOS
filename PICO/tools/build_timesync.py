"""One-shot BW-DOS 1.5 clock setter using the Pico WF1 network time row."""
from pathlib import Path
import sys
from asm6502 import ASM, seg
import pico_protocol as api
import pico_ui as ui

BASE, BUF, DATE = 0x4000, 0x5000, 0x733


def build():
    a = ASM(BASE)
    A, I, E, L, R = a.a, a.i, a.e, a.label, a.r

    def put(addr, n):
        I(0xa9, n)
        A(0x8d, addr)

    def jump_if(op, label):
        E(op ^ 0x20, 3)
        A(0x4c, label)

    def call(label):
        A(0x20, label)

    messages = {
        'banner': ui.console_title('TIME SYNC','1.0'),
        'start': 'WAITING FOR WI-FI / NETWORK TIME',
        'dos': 'NEEDS BW-DOS 1.5',
        'driver': 'CHECK CLOCK DRIVER: D1:>DOS>CLOCK.SYS ON',
        'ioerror': 'NO PICO WI-FI RESPONSE',
        'timeout': 'NO TIME - CHECK WIFI.CFG AND NTP',
        'bad': 'INVALID PICO DATE OR TIME',
        'ok': 'BW-DOS CLOCK SET  00.00.00  00:00:00',
    }
    E(0xd8)
    call('banner')
    call('start')
    call('api_timesync')
    I(0xc9, 1)
    jump_if(0xd0, 'failed')
    for i in range(6):
        A(0xad, BUF+i)
        I(0xa2, 48)
        L('tens'+str(i))
        I(0xc9, 10)
        R(0x90, 'units'+str(i))
        I(0xe9, 10)
        E(0xe8)
        A(0x4c, 'tens'+str(i))
        L('units'+str(i))
        A(0x8e, 'ok_text', 18+3*i+(i>=3))
        I(0x09, 48)
        A(0x8d, 'ok_text', 19+3*i+(i>=3))
    A(0x4c, 'ok')
    L('failed')
    A(0xad, BUF+6)
    for status, name in enumerate(('dos','driver','ioerror','timeout','bad'),1):
        I(0xc9,status)
        jump_if(0xf0,name)
    A(0x4c,'ioerror')
    api.bind(a, BUF, 48, 'timesync')
    for name, line in messages.items():
        L(name)
        for i in range(2):
            a.lo(0xa9, name+'_text', bool(i))
            A(0x8d, 0x344+i)
        A(0x4c, 'print')
    L('print')
    put(0x342, 9)  # CIO PUT RECORD on E:
    put(0x348, 80)
    put(0x349, 0)
    I(0xa2, 0)
    A(0x4c, 0xe456)
    for name, line in messages.items():
        L(name+'_text')
        E(*(bytes(c|128 for c in line.encode()) if name=='banner' else line.encode()), 155)
    code = a.finish()
    assert BASE + len(code) < BUF
    return b'\xff\xff' + seg(BASE, code) + seg(0x2e0, BASE.to_bytes(2, 'little'))


if __name__ == '__main__':
    path = Path(sys.argv[1]) if len(sys.argv)>1 else Path('TIMESYNC.COM')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(build())
