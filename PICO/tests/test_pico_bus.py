"""Execute the emitted 6502 code against an instrumented OS SIO vector."""
from pathlib import Path
import sys
import struct
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from py65.devices.mpu6502 import MPU
from asm6502 import ASM
from build_picobus import build,BASE,BUF,CH,SCREEN
import pico_bus as bus


def run(cpu,stop,reply):
    m=cpu.memory
    for _ in range(30000):
        if cpu.pc==0xe459:
            assert m[0x300:0x302]==[0x6d,1] and m[0x303]==0x40
            assert m[0x304:0x306]==[0,BUF>>8] and m[0x307]==m[0x309]==0
            data=reply(m[0x302],m[0x30a],m[0x30b],m[0x308],m[0x306])
            m[0x303]=139 if data is None else 1
            if data is not None:
                assert len(data)==m[0x308]
                m[BUF:BUF+len(data)]=data
            m[0xe459]=0x60
            cpu.a=cpu.x=cpu.y=0x99
        cpu.step()
        if cpu.pc==stop:return
    raise AssertionError(hex(cpu.pc))


def test_calls():
    a=ASM(0x4000)
    bus.bind(a,BUF,76,*bus.CALLS)
    cpu=MPU()
    m=cpu.memory
    code=a.finish()
    m[0x4000:0x4000+len(code)]=code
    for name,(service,lo,hi) in bus.CALLS.items():
        wire=bus.WIRES[service]
        addr=a.labels['pico_'+name]
        m[0x1000:0x1003]=[0x20,addr&255,addr>>8]
        arg=255 if name=='rs232_tx' else 1
        for mode in ('valid','bad','nak'):
            calls=[]
            def reply(cmd,low,high,n,timeout):
                calls.append(cmd)
                assert (cmd,low,high,n,timeout)==(wire.command,arg if lo is None else lo,7 if hi is None else hi,wire.length,wire.timeout)
                if mode=='nak':return None
                b=bytearray(n)
                b[:len(wire.magic)]=wire.magic
                if mode=='bad':b[0]^=1
                return b
            cpu.pc=0x1000
            cpu.x=7
            cpu.a=arg
            run(cpu,0x1003,reply)
            assert cpu.a==int(mode=='valid') and len(calls)==1 and cpu.sp==255,name
    for name,cmd,lo,hi,length,magic in (
        ('rs232_rx',0x6b,0,0x54,68,b'T\x01\x41'),
        ('midi_poll',0x52,1,0,64,b'RXM!\x01\0\x07'),
        ('usb_status',0x55,0,0,8,b'USB!\x05'),
        ('gaia_poll',0x6c,0,0,76,b'GSH!\x01\x02\0\0\x3f')):
        addr=a.labels['pico_'+name]
        m[0x1000:0x1003]=[0x20,addr&255,addr>>8]
        cpu.pc=0x1000
        def broken(c,l,h,n,t):
            assert (c,l,h,n)==(cmd,lo,hi,length)
            return magic.ljust(n,b'\0')
        run(cpu,0x1003,broken)
        assert cpu.a==0
    for arg in (0,65,255):
        addr=a.labels['pico_midi_select']
        m[0x1000:0x1003]=[0x20,addr&255,addr>>8]
        cpu.pc=0x1000
        cpu.a=arg
        run(cpu,0x1003,None)
        assert cpu.a==0 and m[0x303]==0
    try:bus.bind(ASM(0x4000),BUF,67,'rs232_rx')
    except ValueError:pass
    else:raise AssertionError('short buffer accepted')


class Dashboard:
    def __init__(self,mode):
        self.cpu=MPU()
        self.m=m=self.cpu.memory
        b,self.labels=build()
        i=2
        while i<len(b):
            lo,hi=struct.unpack_from('<HH',b,i)
            i+=4
            m[lo:hi+1]=b[i:i+hi-lo+1]
            i+=hi-lo+1
        self.mode=mode
        self.calls=[]
        self.op=0
        self.cpu.pc=0x1000
        m[0x1000:0x1003]=[0x20,0,BASE>>8]
        m[0x14]=247
        m[0x22f]=34
        m[0x2c6]=54
        self.tick()
        for _ in range(5):self.tick()
        assert [c for c,_ in self.calls]==[0x49,0x55,0x52,0x66,0x69]
        self.tick(12)
    def get(self,key):return self.m[self.labels[key]]
    def tick(self,key=255):
        self.m[CH]=key
        old=len(self.calls)
        # Simulate VBI during the frame wait, including low-byte wrap.
        if self.cpu.pc==self.labels['main']:
            self.m[0x14]=(self.m[0x14]+1)&255
        run(self.cpu,self.labels['frame_wait'],self.response)
        self.m[0x14]=(self.m[0x14]+1)&255
        if key==28:
            for _ in range(2):
                run(self.cpu,self.labels['frame_wait'],self.response)
                self.m[0x14]=(self.m[0x14]+1)&255
        run(self.cpu,0x1003 if key==28 else self.labels['main'],self.response)
        assert len(self.calls)-old<=1
    def response(self,c,l,h,n,t):
        self.calls.append((c,l))
        if c!=0x6c:
            return {0x49:b'MIDI',0x55:b'USB!',0x52:b'RXM!\1',0x66:b'PCS!\2',0x69:b'TRM!\1'}[c].ljust(n,b'\0')
        assert h==0 and n==76 and l in (0,1,6,11)
        if l:self.op=l
        if self.mode=='nak':return None
        r=bytearray(n)
        r[:5]=b'GSH!\1'
        r[5]=2 if l or self.mode=='timeout' else 3
        r[7]=self.op if self.mode!='stale' else 9
        if not l and self.op in (6,11):
            r[8]=56
            r[10]=25
            r[14:16]=b'\x93\x06'
            if self.mode=='repair' and self.op==6:r[5],r[10],r[13]=4,2,1
            if self.mode=='short':r[14]=0x92
            if self.mode=='device':r[5],r[13]=4,2
        return r


def test_jobs():
    for mode,expected in [('normal',2),('repair',2),('short',3),('nak',3),('stale',3),('timeout',4),('device',5)]:
        d=Dashboard(mode)
        for i in range(800):
            if d.get('job_state')!=1:break
            d.tick(12 if i==0 else 255)
        assert d.get('job_state')==expected,mode
        ops=[l for c,l in d.calls if c==0x6c and l]
        assert ops==([1,6,11] if mode=='repair' else [1] if mode in ('nak','stale','timeout') else [1,6]),ops
        assert d.get('job_count')==(25 if expected==2 else 0)
    d=Dashboard('timeout')
    d.tick(28)
    assert d.m[0x22f]==34 and d.m[0x2c6]==54 and d.cpu.sp==255


if __name__=='__main__':
    test_calls()
    test_jobs()
    print('PASS',len(bus.CALLS),'PICO Bus calls, bad replies, NAK, capture, repair, timeout, ESC')
