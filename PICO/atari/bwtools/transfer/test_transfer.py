"""Execute generated 6502 code with mocked CIO/SIO; no real DOS or USB emulation."""
import struct
from build_transfer import build,BASE,CIO,SIO
class CPU:
    def __init__(self,export,payload=b'',name='TEST.BIN',drive='4',exists=False,fail_cmd=None,answers=(),probe_status=None,close_status=None,write_open_status=None,listing_available=True,extra_entries=None):
        data,self.labels=build(export);self.m=bytearray(65536);self.pc=BASE;p=2
        while p<len(data):
            s,e=struct.unpack_from('<HH',data,p);p+=4;n=e-s+1;self.m[s:e+1]=data[p:p+n];p+=n
        self.a=self.x=self.y=0;self.z=self.c=self.n=False;self.stack=[];self.exited=False;self.m[0x350]=255
        self.reboot=False;self.frames=0;self.m[0x14]=240
        self.m[0x2c5:0x2c9]=b'\x0e\0\0\0'
        self.input=[name.encode()+b'\x9b',drive.encode()+b'\x9b']+[v.encode()+b'\x9b' for v in answers];self.probe_status=probe_status;self.close_status=close_status;self.write_open_status=write_open_status;self.opens=[];self.screen=b'';self.fat=({'TEST.BIN':payload} if not export else ({'TEST.BIN':b'OLD'} if exists else {}));self.atr=({'D'+drive+':TEST.BIN':payload} if export else ({'D'+drive+':TEST.BIN':b'OLD'} if exists else {}));self.mode=0;self.file=None;self.pos=0;self.fatname=None;self.temp=bytearray();self.commands=[];self.fail_cmd=fail_cmd;self.listing_available=listing_available;self.extra_entries=extra_entries or {}
    def f(self,v):v&=255;self.z=v==0;self.n=bool(v&128);return v
    def byte(self):v=self.m[self.pc];self.pc+=1;return v
    def word(self):return self.byte()|self.byte()<<8
    def get(self,p):return self.m[p]|self.m[p+1]<<8
    def put(self,p,v):self.m[p:p+2]=struct.pack('<H',v)
    def cio(self):
        m=self.m;x=0x340+self.x;cmd=m[x+2];buf=self.get(x+4);n=self.get(x+8);status=1
        if self.x==0:
            if cmd==11:self.screen+=bytes(m[buf:buf+n])
            elif cmd==5:
                v=self.input.pop(0);m[buf:buf+len(v)]=v;self.put(x+8,len(v))
            else:raise AssertionError(cmd)
        else:
            assert self.x==0x10
            if cmd==3:
                name=bytes(m[buf:buf+16]).split(b'\x9b')[0].decode();mode=m[x+10]
                self.opens.append(mode)
                if mode==4 and self.probe_status is not None:status=self.probe_status
                elif mode==8 and self.write_open_status is not None:status=self.write_open_status
                elif mode==4 and name not in self.atr:status=170
                else:
                    self.file=name;self.pos=0;m[x]=1
                    if mode==8:self.atr[name]=b''
            elif cmd==12:
                self.file=None;m[x]=255
                if self.close_status is not None:status=self.close_status
            elif cmd==7:
                v=self.atr[self.file][self.pos:self.pos+n];self.pos+=len(v);m[buf:buf+len(v)]=v;self.put(x+8,len(v));status=1 if len(v)==n else 136
            elif cmd==11:self.atr[self.file]+=bytes(m[buf:buf+n])
            else:raise AssertionError(cmd)
        self.a=0x91;self.x=0x77;self.y=self.f(status);m[x+3]=status
    def sio(self):
        m=self.m;cmd=m[0x302];aux=self.get(0x30a);buf=self.get(0x304);n=self.get(0x308);direction=m[0x303];self.commands.append((cmd,aux));assert m[0x300:0x302]==b'\x6d\x01'
        status=1;out=None
        if cmd==self.fail_cmd or (cmd,aux)==self.fail_cmd:status=144
        elif cmd==0x60:assert n==8 and direction==64;out=b'XFER\x01\x80'+bytes([self.mode,0])
        elif cmd in (0x61,0x63):
            assert n==13 and direction==128;name=bytes(m[buf:buf+n]).split(b'\0')[0].decode()
            if (cmd==0x61 and name not in self.fat) or (cmd==0x63 and name in self.fat):status=144
            else:self.mode=1 if cmd==0x61 else 2;self.fatname=name
        elif cmd==0x67:
            assert n==18 and direction==64 and self.mode==0
            entries=list({**self.extra_entries,**self.fat}.items())
            if not self.listing_available:status=144
            elif aux>=len(entries):out=bytes([1])+bytes(17)
            else:
                name,data=entries[aux];out=bytes([0])+name.encode().ljust(13,b'\0')+struct.pack('<I',len(data))
        elif cmd==0x62:
            assert n==130 and direction==64 and self.mode==1;v=self.fat[self.fatname][aux*128:aux*128+128];out=bytes([len(v),0])+v.ljust(128,b'\0')
        elif cmd==0x64:
            assert n==130 and direction==128 and self.mode==2;assert aux*128==len(self.temp);v=bytes(m[buf:buf+n]);assert 0<v[0]<=128 and v[1]==0 and not any(v[2+v[0]:]),(aux,v.hex(),self.labels);self.temp.extend(v[2:2+v[0]])
        elif cmd==0x65:
            assert n==8 and direction==64
            if aux and self.mode==2:self.fat[self.fatname]=bytes(self.temp)
            self.mode=0;self.temp.clear();out=b'XFER\x01\x80\0\0'
        else:raise AssertionError(cmd)
        if out is not None:m[buf:buf+len(out)]=out
        m[0x303]=status;self.a=0x91;self.x=0x77;self.y=self.f(status)
    def step(self):
        op=self.byte();m=self.m
        if op in (0xa9,0xa2,0xa0):setattr(self,{0xa9:'a',0xa2:'x',0xa0:'y'}[op],self.f(self.byte()))
        elif op==0xad:self.a=self.f(m[self.word()])
        elif op==0xbd:self.a=self.f(m[self.word()+self.x])
        elif op in (0x8d,0x9d):m[self.word()+(self.x if op==0x9d else 0)]=self.a
        elif op in (0xc9,0xe0,0xcd,0xdd):
            v=m[self.word()+(self.x if op==0xdd else 0)] if op in (0xcd,0xdd) else self.byte();a=self.x if op==0xe0 else self.a;self.c=a>=v;self.f(a-v)
        elif op==0x29:self.a=self.f(self.a&self.byte())
        elif op==0x4a:self.c=bool(self.a&1);self.a=self.f(self.a>>1)
        elif op==0x0a:self.c=bool(self.a&128);self.a=self.f(self.a<<1)
        elif op==0x18:self.c=False
        elif op==0x38:self.c=True
        elif op==0x0d:self.a=self.f(self.a|m[self.word()])
        elif op in (0x69,0x6d,0xed):
            v=self.byte() if op==0x69 else m[self.word()]
            result=self.a-v-(not self.c) if op==0xed else self.a+v+self.c
            self.c=result>=0 if op==0xed else result>255;self.a=self.f(result)
        elif op==0xe8:self.x=self.f(self.x+1)
        elif op in (0xee,0xfe,0xce):k=self.word()+(self.x if op==0xfe else 0);m[k]=self.f(m[k]+(-1 if op==0xce else 1))
        elif op==0xca:self.x=self.f(self.x-1)
        elif op==0xaa:self.x=self.f(self.a)
        elif op==0x98:self.a=self.f(self.y)
        elif op==0xd8:pass
        elif op in (0xf0,0xd0,0xb0,0x90,0x10,0x30):
            d=self.byte();d-=256 if d>=128 else 0
            if {0xf0:self.z,0xd0:not self.z,0xb0:self.c,0x90:not self.c,0x10:not self.n,0x30:self.n}[op]:self.pc+=d
        elif op==0x4c:self.pc=self.word()
        elif op==0x20:
            v=self.word()
            if v==SIO:self.sio()
            elif v==CIO:self.cio()
            else:self.stack.append(self.pc);self.pc=v
        elif op==0x60:
            if not self.stack:self.exited=True
            else:self.pc=self.stack.pop()
        else:raise AssertionError((hex(op),hex(self.pc-1)))
    def run(self):
        for _ in range(5000000):
            if self.exited:return self
            self.step()
        raise AssertionError('timeout')


class TransferCPU(CPU):
    """Keep IMPORT2 timing and reboot assertions out of the shared emulator."""
    def step(self):
        if self.pc==0xe477:
            assert self.file is None and self.mode==0 and self.commands[-1]==(0x65,1)
            assert self.frames==60 and b'REBOOTING' in self.screen
            self.reboot=self.exited=True
            return
        if self.pc==self.labels.get('wait'):
            self.frames+=1
            self.m[0x14]=(self.m[0x14]+1)&255
        super().step()

    def run(self):
        super().run()
        assert self.reboot==(b'TRANSFER COMPLETE' in self.screen)
        if not self.reboot:assert self.m[0x2c5:0x2c9]==b'\x0e\0\0\0'
        return self


if __name__=='__main__':
    for n in [0,1,127,128,129,256,257,8193]:
        v=bytes(i%256 for i in range(n))
        c=TransferCPU(False,v).run();assert c.atr.get('D4:TEST.BIN')==v and c.reboot,(n,c.screen)
        c=TransferCPU(True,v).run();assert c.fat.get('TEST.BIN')==v and b'Transfer complete' in c.screen,(n,c.screen)
    for exp in (False,True):
        c=TransferCPU(exp,b'NEW',exists=True,answers=('N',)).run();assert (c.fat if exp else c.atr).get('TEST.BIN' if exp else 'D4:TEST.BIN')==b'OLD' and b'Transfer complete' not in c.screen
        for invalid in ['../BOOT.ATR','A*','A.','ABCDEFGHI','1ABC','A.ABCD','']:
            c=TransferCPU(exp,name=invalid).run();assert b'Invalid name' in c.screen and c.commands==[(0x60,0)]
    c=TransferCPU(False,b'ABC',drive='1').run();assert b'Invalid name' in c.screen and not c.atr
    for exp,cmd in [(False,0x62),(True,0x64)]:
        c=TransferCPU(exp,b'ABC',fail_cmd=cmd).run();assert b'Transfer failed' in c.screen and c.commands[-1]==(0x65,0) and c.mode==0
    c=TransferCPU(False,b'ABC',name='test.bin').run();assert c.atr['D4:TEST.BIN']==b'ABC'
    for exp in (False, True):
        c=TransferCPU(exp,b'BW-DOS',drive='8').run(); assert (c.fat.get('TEST.BIN') if exp else c.atr.get('D8:TEST.BIN'))==b'BW-DOS'
        for invalid_drive in ('5','6','7','9'):
            c=TransferCPU(exp,drive=invalid_drive).run();assert b'Invalid name' in c.screen
    for exp in (False,True):
        for n in (0,1,127,128,129,259,2048,2049,8193):
            v=bytes(i%256 for i in range(n));c=TransferCPU(exp,v,listing_available=False).run()
            # Compare layout after checking the actual inverse-space ATASCII.
            if not exp:
                assert b'#' not in c.screen and b'\xa0'*16 in c.screen and c.reboot
                c.screen=c.screen.replace(b'\xa0',b'#')
            assert f'DONE [################] {n:07d} B'.encode() in c.screen,(exp,n,c.screen)
            assert b'COPY [................] 0000000 B' in c.screen
            if n>=128:assert b'COPY [#...............] 0000128 B' in c.screen
            if n>=2048:assert b'COPY [...............#] 0002048 B' in c.screen
            if n>=2049:assert b'COPY [#...............] ' in c.screen
            assert c.screen.count(b'\x1e')==33*((n+127)//128+1)
        for fail in ((0x64 if exp else 0x62,1),(0x65,1)):
            c=TransferCPU(exp,bytes(259),fail_cmd=fail,listing_available=False).run()
            if not exp:
                assert not c.reboot
                c.screen=c.screen.replace(b'\xa0',b'#')
            assert b'DONE [' not in c.screen and b'Transfer failed' in c.screen and c.mode==0
            assert b'COPY [#...............] 0000128 B' in c.screen
    for answer in ('Y','y'):
        for payload in (b'', b'X', bytes(range(256))+b'END'):
            c=TransferCPU(False,payload,exists=True,answers=(answer,)).run()
            assert c.atr['D4:TEST.BIN']==payload and c.opens==[4,8] and c.reboot
    for answers in (('N',),('n',),('',),('YES', 'x', 'N')):
        c=TransferCPU(False,b'NEW',exists=True,answers=answers).run()
        assert c.atr['D4:TEST.BIN']==b'OLD' and c.opens==[4] and c.commands==[(0x60,0)] and b'Original file retained' in c.screen
        assert c.screen.count(b'OVERWRITE?')==len(answers)
    c=TransferCPU(False,b'NEW',exists=True,answers=('?', 'y')).run();assert c.atr['D4:TEST.BIN']==b'NEW'
    c=TransferCPU(False,b'NEW',exists=True,answers=('Y',),fail_cmd=0x61).run();assert c.atr['D4:TEST.BIN']==b'OLD' and c.opens==[4] and c.mode==0
    c=TransferCPU(False,b'NEW',exists=True,answers=('Y',),write_open_status=167).run();assert c.atr['D4:TEST.BIN']==b'OLD' and c.mode==0 and b'Transfer failed' in c.screen
    c=TransferCPU(False,b'NEW',exists=True,probe_status=167).run();assert c.atr['D4:TEST.BIN']==b'OLD' and c.opens==[4] and b'OVERWRITE?' not in c.screen
    c=TransferCPU(False,b'NEW',exists=True,close_status=144).run();assert c.atr['D4:TEST.BIN']==b'OLD' and c.opens==[4] and b'OVERWRITE?' not in c.screen
    c=TransferCPU(False,b'NEW',exists=True,answers=('Y',),fail_cmd=0x62).run();assert b'Destination may be incomplete' in c.screen and c.mode==0
    c=TransferCPU(False,b'NEW',drive='8',exists=True,answers=('Y',)).run();assert c.atr['D8:TEST.BIN']==b'NEW'
    # Determinate import: exact floor(16 * accepted / size), capped at 15
    # until close and commit; confirm 32-bit directory size and multiple entries.
    for n in (1,129,259,2048,2049,8193,65537):
        payload=bytes(i%256 for i in range(n))
        c=TransferCPU(False,payload,extra_entries={'OTHER.BIN':b'X'}).run()
        assert c.atr['D4:TEST.BIN']==payload and (0x67,1) in c.commands
        assert c.reboot and c.screen.startswith(b'\x7d\xa0\xd0\xc9\xc3\xcf')
        assert c.m[0x2c5:0x2c9]==bytes([0x9e,0x94,0,0x94])
        assert b'DONE ['+b'\xa0'*16+b']' in c.screen
        c.screen=c.screen.replace(b'\xa0',b'#')
        for copied in range(128,n,128):
            filled=min(15,copied*16//n)
            assert f'COPY [{"#"*filled}{"."*(16-filled)}] {copied:07d} B'.encode() in c.screen,(n,copied)
        assert f'COPY [{"#"*15}.] {n:07d} B'.encode() in c.screen
        assert f'DONE [################] {n:07d} B'.encode() in c.screen
    c=TransferCPU(False,bytes(2048),fail_cmd=(0x65,1)).run()
    assert not c.reboot and b'COPY ['+b'\xa0'*15+b'.] 0002048 B' in c.screen and b'DONE [' not in c.screen
    c=TransferCPU(False,b'NEW',close_status=144).run()
    assert not c.reboot and c.commands[-1]==(0x65,0) and b'DONE [' not in c.screen
    for drive in '2348':
        assert TransferCPU(False,b'NEW',drive=drive).run().reboot
    print('PASS inverse title, solid blocks, palette restore, success-only COLDSV and frame wrap')
    print('PASS proportional import progress, directory lookup, 64 KiB boundary, commit-only completion, default No')
    print('PASS explicit Y/y overwrite, N/n preservation, invalid answer retry, D8, source failure before truncation, probe/close/write-open errors and partial-write warning')
    print('PASS live byte count, cycling activity, empty files, 16-block wrap, commit-only DONE, failed block and commit')
    print('PASS D8 and unsupported drive validation')
    print('PASS 16 binary boundary cases, export no overwrite, name/drive validation, cleanup on failed SIO, lowercase conversion')
