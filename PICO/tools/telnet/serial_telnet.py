"""Serial-to-Telnet bridge for Atari ICET100. Python 3 + pyserial."""
import argparse
import select
import socket
import time

IAC, DONT, DO, WONT, WILL, SB, SE = 255, 254, 253, 252, 251, 250, 240
ECHO, SGA, TTYPE, NAWS = 1, 3, 24, 31


def quote(data):
    return data.replace(b'\xff', b'\xff\xff')


class Telnet:
    def __init__(self):
        self.state = 'data'
        self.verb = 0
        self.sub = bytearray()
        self.local = set()
        self.remote = set()
        self.cr = False

    @staticmethod
    def command(verb, opt):
        return bytes((IAC, verb, opt))

    @staticmethod
    def subneg(opt, data):
        return bytes((IAC, SB, opt)) + quote(data) + bytes((IAC, SE))

    def feed(self, data):
        """Return terminal bytes and replies to send to the server."""
        out, reply = bytearray(), bytearray()
        for b in data:
            if self.state == 'data':
                if b == IAC:
                    self.state = 'iac'
                    continue
                if self.cr and b == 0:
                    self.cr = False
                    continue
                out.append(b)
                self.cr = b == 13
            elif self.state == 'iac':
                self.state = 'data'
                if b == IAC:
                    out.append(b)
                    self.cr = False
                elif b in (DO, DONT, WILL, WONT):
                    self.verb, self.state = b, 'option'
                elif b == SB:
                    self.sub.clear()
                    self.state = 'sub'
            elif self.state == 'option':
                self.state = 'data'
                if self.verb == DO:
                    if b in (SGA, TTYPE, NAWS):
                        if b not in self.local:
                            self.local.add(b)
                            reply += self.command(WILL, b)
                            if b == NAWS:
                                reply += self.subneg(NAWS, bytes((0, 80, 0, 24)))
                    else:
                        reply += self.command(WONT, b)
                elif self.verb == WILL:
                    if b in (ECHO, SGA):
                        if b not in self.remote:
                            self.remote.add(b)
                            reply += self.command(DO, b)
                    else:
                        reply += self.command(DONT, b)
                elif self.verb == DONT and b in self.local:
                    self.local.remove(b)
                    reply += self.command(WONT, b)
                elif self.verb == WONT and b in self.remote:
                    self.remote.remove(b)
                    reply += self.command(DONT, b)
            elif self.state == 'sub':
                if b == IAC:
                    self.state = 'sub_iac'
                elif len(self.sub) < 256:
                    self.sub.append(b)
                else:
                    self.state = 'discard'
            elif self.state == 'sub_iac':
                if b == SE:
                    if self.sub == bytes((TTYPE, 1)) and TTYPE in self.local:
                        reply += self.subneg(TTYPE, b'\x00VT100')
                    self.state = 'data'
                elif b == IAC:
                    if len(self.sub) < 256:
                        self.sub.append(IAC)
                        self.state = 'sub'
                    else:
                        self.state = 'discard'
                else:
                    self.state = 'discard'
            elif self.state == 'discard':
                if b == IAC:
                    self.state = 'discard_iac'
            elif self.state == 'discard_iac':
                self.state = 'data' if b == SE else 'discard'
        return bytes(out), bytes(reply)


def encode_serial(data):
    # NVT non-binary carriage return; VT100 sends CR on Return.
    return quote(data.replace(b'\r', b'\r\x00'))


def self_test():
    t = Telnet()
    assert t.feed(b'hello\x1b[H') == (b'hello\x1b[H', b'')
    assert t.feed(b'\xff') == (b'', b'')
    assert t.feed(bytes((DO, TTYPE))) == (b'', bytes((IAC, WILL, TTYPE)))
    assert t.feed(bytes((IAC, SB, TTYPE, 1, IAC))) == (b'', b'')
    assert t.feed(bytes((SE,))) == (b'', Telnet.subneg(TTYPE, b'\x00VT100'))
    assert t.feed(bytes((IAC, DO, NAWS))) == (b'', Telnet.command(WILL, NAWS) + Telnet.subneg(NAWS, b'\x00P\x00\x18'))
    assert t.feed(bytes((IAC, WILL, ECHO))) == (b'', Telnet.command(DO, ECHO))
    assert t.feed(bytes((IAC, WILL, 0))) == (b'', Telnet.command(DONT, 0))
    assert t.feed(b'\r') == (b'\r', b'')
    assert t.feed(b'\x00\r\n\xff\xff') == (b'\r\n\xff', b'')
    assert encode_serial(b'A\r\xff') == b'A\r\x00\xff\xff'
    print('PASS: fragmented negotiation, terminal type, window size, echo, NVT CR, escaped IAC and ANSI transparency')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('host', nargs='?')
    p.add_argument('--port', type=int, default=23)
    p.add_argument('--com', default='COM12')
    p.add_argument('--baud', type=int, default=9600)
    p.add_argument('--cps', type=int, default=300, help='Maximum downstream characters/sec')
    p.add_argument('--terminal-online', action='store_true', help='Confirm Atari is already online in raw terminal mode')
    p.add_argument('--self-test', action='store_true')
    a = p.parse_args()
    if a.self_test:
        self_test(); return
    if not a.host or not a.terminal_online:
        p.error('Start ICET100 first, then specify host and --terminal-online')
    if not 1 <= a.port <= 65535 or not 1 <= a.cps <= a.baud // 10:
        p.error('Invalid port or pacing rate')
    import serial
    t = Telnet()
    pending = bytearray()
    due = time.monotonic()
    received = sent = 0
    try:
        with socket.create_connection((a.host, a.port), timeout=10) as net:
            net.settimeout(2)
            net.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            with serial.Serial(a.com, a.baud, timeout=0, write_timeout=2,
                               bytesize=8, parity='N', stopbits=1,
                               xonxoff=False, rtscts=False, dsrdtr=False) as ser:
                print(f'{a.com} {a.baud} 8N1 <-> {a.host}:{a.port}; paced at {a.cps} chars/s. Ctrl+C to stop.', flush=True)
                eof = False
                while not eof or pending:
                    if not eof and len(pending) < 8192 and select.select([net], [], [], 0)[0]:
                        packet = net.recv(2048)
                        if not packet:
                            eof = True
                        else:
                            data, replies = t.feed(packet)
                            pending.extend(data)
                            if replies:
                                net.sendall(replies)
                    if not eof and ser.in_waiting:
                        raw = ser.read(min(ser.in_waiting, 256))
                        if raw:
                            net.sendall(encode_serial(raw)); sent += len(raw)
                    now = time.monotonic()
                    if pending and now >= due:
                        block = bytes(pending[:8])
                        n = ser.write(block)
                        if n != len(block):
                            raise OSError('Partial serial write')
                        del pending[:n]; received += n
                        due = max(now, time.monotonic()) + n / a.cps
                    else:
                        time.sleep(.002)
    except KeyboardInterrupt:
        print('\nStopped by operator.')
    finally:
        print(f'Forwarded {received} network bytes to Atari, {sent} Atari bytes to network.')
        print('Close terminal on Atari; disconnect remote serial transmitter and restart Pico before PC deployment.')


if __name__ == '__main__':
    main()
