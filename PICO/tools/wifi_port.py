"""Authenticated line transport for PicoSIO over a trusted private LAN."""
import hmac
import ipaddress
import re
import socket


class WifiPort:
    wireless=True

    def __init__(self,address,key):
        ip=ipaddress.IPv4Address(address)
        if not ip.is_private or ip.is_multicast or ip.is_unspecified:
            raise ValueError('Enter the private IPv4 address shown by WIFI.COM')
        if not re.fullmatch('[0-9a-fA-F]{64}',key):
            raise ValueError('Paste the 64 character FILE_KEY from WIFI.CFG')
        self.key=key.encode('ascii')
        self.seq=0
        self.sock=socket.create_connection((str(ip),2350),timeout=8)
        try:
            self.sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
            self.f=self.sock.makefile('rb')
            hello=self.f.readline(48)
            if not re.fullmatch(rb'WF1 [0-9a-f]{32}\n',hello):
                raise OSError('Not a Pico Wi-Fi file session')
            self.nonce=hello[4:-1]
        except BaseException:
            self.close()
            raise

    @property
    def timeout(self):return self.sock.gettimeout()

    @timeout.setter
    def timeout(self,seconds):self.sock.settimeout(seconds)

    def mac(self,side,data):
        prefix=self.nonce+b':'+side+b':%08x:'%self.seq
        return hmac.digest(self.key,prefix+data,'sha256').hex().encode('ascii')

    def write(self,data):
        if not re.fullmatch(rb'[ -~]{1,299}\n',data):
            raise ValueError('Invalid Pico command')
        self.sock.sendall(self.mac(b'Q',data[:-1])+b' '+data)
        return len(data)

    def readline(self):
        line=self.f.readline(620)
        tag,sep,payload=line.partition(b' ')
        if not sep or not payload.endswith(b'\n') or not hmac.compare_digest(tag,self.mac(b'R',payload[:-1])):
            raise OSError('Wi-Fi session lost or authentication failed. Check WIFISYNC and FILE_KEY.')
        self.seq+=1
        return payload

    def close(self):
        if hasattr(self,'f'):self.f.close()
        self.sock.close()

    def __enter__(self):return self
    def __exit__(self,*exc):self.close()
