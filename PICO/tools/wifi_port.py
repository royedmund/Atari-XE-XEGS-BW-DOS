"""WF2 stop-and-wait transport for an explicitly opened, trusted LAN session."""
import ipaddress
import re
import socket

PRIVATE=tuple(map(ipaddress.IPv4Network,('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')))

class WifiPort:
    wireless=True

    def __init__(self,address):
        ip=ipaddress.IPv4Address(address)
        if not any(ip in block for block in PRIVATE):
            raise ValueError('Enter the private IPv4 address shown by PCSYNC or WIFISYNC.')
        self.sock=socket.create_connection((str(ip),2350),timeout=8)
        try:
            self.sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
            self.f=self.sock.makefile('rb')
            if self.f.readline(48)!=b'WF2 LAN\n':
                raise OSError('Expected Pico 2 W LAN firmware 0.7.5 or newer.')
        except BaseException:
            self.close()
            raise

    @property
    def timeout(self):return self.sock.gettimeout()

    @timeout.setter
    def timeout(self,seconds):self.sock.settimeout(seconds)

    def write(self,data):
        if not re.fullmatch(rb'[ -~]{1,299}\n',data):
            raise ValueError('Invalid Pico command')
        self.sock.sendall(b'WF2 '+data)
        return len(data)

    def readline(self):
        line=self.f.readline(550)
        if not re.fullmatch(rb'WF2 [ -~]{1,543}\n',line):
            raise OSError('Invalid reply or Wi-Fi session closed. Check the Atari sync screen.')
        return line[4:]

    def close(self):
        if hasattr(self,'f'):self.f.close()
        self.sock.close()

    def __enter__(self):return self
    def __exit__(self,*exc):self.close()
