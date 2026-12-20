"""One-shot BW-DOS 1.5 clock setter using the Pico WF1 network time row."""
from pathlib import Path
import sys
from asm6502 import ASM, seg
import pico_bus
import pico_ui as ui

BASE, BUF, DATE = 0x4000, 0x5000, 0x733
STAMP = BUF + 8 + 8  # screen codes YYYY-MM-DD  HH:MM:SS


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

    def command(n):
        I(0xa9, n)
        call('send')
        jump_if(0xf0, 'ioerror')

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
    for addr, value in [(0x700, 83), (0x703, 66), (0x704, 87), (0x705, 0x15)]:
        A(0xad, addr)
        I(0xc9, value)
        jump_if(0xd0, 'dos')
    for addr in (0x706, 0x708):
        A(0xad, addr+1)
        I(0xc9, 7)
        jump_if(0x90, 'driver')
    call('banner')
    call('start')
    put('tag', 0x58)
    command(6)  # NETTIME
    command(3)  # explicit sync, including manual Wi-Fi mode
    put('tries', 180)
    L('poll')
    # Yield about a sixth of a second between requests on the SIO bus.
    A(0xad, 20)
    E(0x18)
    I(0x69, 9)
    L('wait')
    A(0xcd, 20)
    R(0xd0, 'wait')
    command(0)
    A(0xad, BUF+3)
    R(0xf0, 'next')
    A(0xad, BUF+5)
    I(0xc9, 8)
    R(0xd0, 'next')
    A(0xad, STAMP)
    I(0xc9, 18)  # '2' in screen codes
    R(0xf0, 'parse')
    L('next')
    A(0xce, 'tries')
    R(0xd0, 'poll')
    call('close')
    A(0x4c, 'timeout')

    L('parse')
    for off, ch in [(1,'0'),(4,'-'),(7,'-'),(10,' '),(11,' '),(14,':'),(17,':')]:
        A(0xad, STAMP+off)
        I(0xc9, ord(ch)-32)
        jump_if(0xd0, 'invalid')
    # Convert directly into BW_DATER / BW_TIMER order, staging until valid.
    for i, (off, low, high) in enumerate([(8,1,31),(5,1,12),(2,24,99),
                                          (12,0,23),(15,0,59),(18,0,59)]):
        I(0xa2, off)
        call('pair')
        I(0xc9, low)
        jump_if(0x90, 'invalid')
        I(0xc9, high+1)
        jump_if(0xb0, 'invalid')
        A(0x8d, 'local', i)
        for k in (0, 1):
            A(0xad, STAMP+off+k)
            I(0x09, 32)
            A(0x8d, 'ok_text', 18+3*i+(i>=3)+k)
    A(0xae, 'local', 1)
    I(0xe0, 2)
    R(0xd0, 'normal')
    A(0xad, 'local', 2)
    I(0x29, 3)
    R(0xd0, 'normal')
    I(0xa9, 29)
    R(0xd0, 'check')
    L('normal')
    A(0xbd, 'days')
    L('check')
    A(0xcd, 'local')
    R(0x90, 'invalid')
    call('close')
    I(0xa2, 5)
    L('copy')
    A(0xbd, 'local')
    A(0x9d, DATE)
    E(0xca)
    R(0x10, 'copy')
    call('settd')
    # A stub GETTD must not pass verification by leaving our input intact.
    put(DATE, 0)
    call('gettd')
    I(0xa2, 5)
    L('verify')
    A(0xbd, DATE)
    A(0xdd, 'local')
    jump_if(0xd0, 'driver')
    E(0xca)
    R(0x10, 'verify')
    A(0x4c, 'ok')
    L('invalid')
    call('close')
    A(0x4c, 'bad')
    L('pair')
    for k in (0, 1):
        A(0xbd, STAMP+k)
        E(0x38)
        I(0xe9, 16)
        I(0xc9, 10)
        R(0xb0, 'digit_error')
        if not k:
            E(0x0a)
            A(0x8d, 'temp')
            E(0x0a, 0x0a, 0x18)
            A(0x6d, 'temp')
            A(0x8d, 'temp')
    E(0x18)
    A(0x6d, 'temp')
    E(0x60)
    L('digit_error')
    E(0x68, 0x68)  # discard pair return
    A(0x4c, 'invalid')
    L('settd')
    A(0x6c, 0x708)
    L('gettd')
    A(0x6c, 0x706)
    L('close')
    I(0xa9, 2)
    L('send')
    call('wire')
    E(0x48)
    A(0xad, 'tag')
    I(0x49, 1)
    A(0x8d, 'tag')
    E(0x68, 0x60)
    pico_bus.emit(a, 'wire', 'wifi', BUF, high='tag')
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
    L('days')
    E(0,31,28,31,30,31,30,31,31,30,31,30,31)
    L('local')
    E(*bytes(6))
    for var in ('temp', 'tag', 'tries'):
        L(var)
        E(0)
    code = a.finish()
    assert BASE + len(code) < BUF
    return b'\xff\xff' + seg(BASE, code) + seg(0x2e0, BASE.to_bytes(2, 'little'))


if __name__ == '__main__':
    path = Path(sys.argv[1]) if len(sys.argv)>1 else Path('TIMESYNC.COM')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(build())
