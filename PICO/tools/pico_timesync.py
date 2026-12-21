"""Shared PICO Bus 78. One blocking sync with no console or page-six dependency."""
from asm6502 import ASM
import pico_bus

def routine(base, BUF, ops):
    DATE = 0x733
    STAMP = BUF+16
    a = ASM(base)
    A, I, E, L, R = a.a, a.i, a.e, a.label, a.r

    def put(addr, n):
        I(0xa9, n)
        A(0x8d, addr)

    # A relative branch can reach only -128..127 bytes. Invert its test
    # to skip the three-byte absolute JMP when the condition is false.
    def jump_if(op, label):
        E(op ^ 0x20, 3)
        A(0x4c, label)

    def call(label):
        A(0x20, label)

    def command(name):
        I(0xa9, ops[name])
        call('send')
        jump_if(0xf0, 'transport')

    E(0xd8)
    # Check the BW-DOS signature and driver vectors before touching the
    # date buffer. A different DOS may use these addresses for other data.
    for addr, value in [(0x700, 83), (0x703, 66), (0x704, 87), (0x705, 0x15)]:
        A(0xad, addr)
        I(0xc9, value)
        jump_if(0xd0, 'dos')
    for addr in (0x706, 0x708):
        A(0xad, addr+1)
        I(0xc9, 7)
        jump_if(0x90, 'driver')
    put('tag', 0x58)
    command('net_time')  # NETTIME
    command('time_sync')  # explicit sync, including manual Wi-Fi mode
    put('tries', 180)
    L('poll')
    # Yield about a sixth of a second between requests on the SIO bus.
    A(0xad, 20)
    E(0x18)
    I(0x69, 9)
    L('wait')
    A(0xcd, 20)
    R(0xd0, 'wait')
    command('net_poll')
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

    # The reply contains Atari screen codes. Check separators before reading
    # digit pairs so a status message cannot be mistaken for a timestamp.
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
    jump_if(0xf0,'ioerror')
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
    # Compare all six bytes read back from DOS. Only then copy the date
    # and time into the caller's reply area and report success.
    L('verify')
    A(0xbd, DATE)
    A(0xdd, 'local')
    jump_if(0xd0, 'driver')
    E(0xca)
    R(0x10, 'verify')
    for i in range(6):
        A(0xad, 'local', i)
        A(0x8d, BUF+i)
    put(BUF+6, 0)
    I(0xa9, 1)
    E(0x60)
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
    I(0xa9, ops['net_close'])
    L('send')
    call('wire')
    E(0x48)
    A(0xad, 'tag')
    I(0x49, 1)
    A(0x8d, 'tag')
    E(0x68, 0x60)
    L('transport')
    call('close')
    A(0x4c,'ioerror')
    for status, name in enumerate(('dos','driver','ioerror','timeout','bad'),1):
        L(name)
        put(BUF+6,status)
        I(0xa9,0)
        E(0x60)
    pico_bus.emit(a, 'wire', 'wifi', BUF, high='tag')
    L('days')
    E(0,31,28,31,30,31,30,31,31,30,31,30,31)
    L('local')
    E(*bytes(6))
    for var in ('temp', 'tag', 'tries'):
        L(var)
        E(0)
    return a.finish()
