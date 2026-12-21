"""Portable Pico SDK media helpers: Canvas, event clips, and terminal transport.

Original implementation of concepts (not code) from FabGL-style services.
The Atari API IDs and wire formats remain defined by pico_protocol.py.
"""
from dataclasses import dataclass
import struct
import re
import pico_protocol as bus

BLOCK=128
PER_PAGE=24
MAX_EVENTS=144
WHITE=255
BLUE=bus.rgb111(4)
CYAN=bus.rgb111(6)
GREEN=bus.rgb111(2)
BLACK=0

class Canvas:
    """Build absolute GFX1 packets for native assembly, BASIC or Python tooling."""
    @staticmethod
    def primitive(op,x=0,y=0,x2=0,y2=0,colour=WHITE):
        if op not in range(103,110) or not 0<=colour<=255:
            raise ValueError('primitive')
        if not all(isinstance(n,int) for n in (x,y,x2,y2,colour)):
            raise ValueError('integer coordinates')
        if op==103:
            if any((x,y,x2,y2)):raise ValueError('clear coordinates')
        elif not(0<=x<640 and 0<=y<480):raise ValueError('origin')
        if op==104 and (x2 or y2):raise ValueError('point')
        if op in (105,106,107) and not(0<=x2<640 and 0<=y2<480):
            raise ValueError('end')
        if op in (106,107) and (x>x2 or y>y2):raise ValueError('box')
        if op in (108,109) and not(0<=x2<=639 and y2==0):raise ValueError('radius')
        # Four little-endian words plus one colour occupy nine bytes. Zero
        # the remaining 75 so every GFX1 draw packet is exactly 84 bytes.
        return struct.pack('<HHHHB',x,y,x2,y2,colour)+bytes(75)

    @staticmethod
    def text(row,col,text,fg=WHITE,bg=BLACK):
        data=text.encode('ascii')
        if not(0<=row<30 and 0<=col<80 and 1<=len(data)<=80-col and
               all(32<=c<=126 for c in data) and 0<=fg<=255 and 0<=bg<=255):
            raise ValueError('text bounds')
        return bytes((row,col,fg,bg))+data.ljust(80,b'\0')

    @staticmethod
    def row(y,height,colours):
        values=bytes(colours)
        if len(values)!=80 or not(0<=y<480 and 1<=height<=255 and y+height<=480):
            raise ValueError('tile row')
        # Operation 110 uses pixel units for y and height. After the reserved
        # zero each colour covers eight pixels, so 80 entries span 640 pixels.
        return struct.pack('<HBB',y,height,0)+values

@dataclass(frozen=True)
class Event:
    time: int
    status: int
    a: int
    b: int=0

    def encode(self,duration):
        s=self.status>>4
        if not(0<=self.time<duration and 8<=s<=14 and 0<=self.a<128 and 0<=self.b<128):
            raise ValueError('MIDI event')
        if s in (12,13) and self.b:raise ValueError('one-data-byte event')
        if s==11 and self.a not in (1,7,10,11,71,72,73,74):raise ValueError('controller')
        return struct.pack('<HBBB',self.time,self.status,self.a,self.b)

def clip_pages(events,duration,loop=False,generation=1):
    """MUS1 fixed pages. Stable order for simultaneous events."""
    events=sorted(events,key=lambda e:e.time)
    if not(1<=len(events)<=MAX_EVENTS and 50<=duration<=60000 and 0<=generation<=255):
        raise ValueError('clip bounds')
    # Each page repeats the same eight-byte header. The remaining 120
    # bytes hold 24 five-byte events. Times are absolute milliseconds
    # from clip start, even on the second and later pages.
    header=struct.pack('<BBHBxxx',len(events),int(bool(loop)),duration,generation)
    return [(header+b''.join(e.encode(duration) for e in events[i:i+PER_PAGE])).ljust(BLOCK,b'\0')
            for i in range(0,len(events),PER_PAGE)]

def note_events(time,ch,note,length,velocity=96):
    if not(0<=ch<16 and 0<=note<128 and 1<=velocity<=127 and length>0):raise ValueError('note')
    # MIDI uses channel numbers 0..15 in the low nibble. For example,
    # ch=9 produces status $99 for note on and $89 for note off.
    return [Event(time,0x90|ch,note,velocity),Event(time+length,0x80|ch,note)]

def note_number(name):
    m=re.fullmatch(r'([A-G])([#b]?)([0-8])',name)
    if not m:raise ValueError(name)
    n=(int(m[3])+1)*12+'C D EF G A B'.index(m[1])+({'#':1,'b':-1,'':0}[m[2]])
    if not 0<=n<=127:raise ValueError(name)
    return n

def score(text,ch=1,program=0,bpm=120):
    """Original text notation: C4:4 E4:8 R:8 G4:2. :n = denominator.
    Rests and dotted notes supported; returns events and duration.
    """
    if not 30<=bpm<=300 or not 0<=ch<16 or not 0<=program<=127:raise ValueError('score setup')
    t=0;events=[Event(0,0xc0|ch,program)]
    for tok in text.split():
        m=re.fullmatch(r'(R|[A-G][#b]?[0-8]):(1|2|4|8|16|32)(\.?)[ ]*',tok)
        if not m:raise ValueError(tok)
        length=240000//(bpm*int(m[2]))
        if m[3]:length=length*3//2
        if m[1]!='R':events+=note_events(t,ch,note_number(m[1]),max(1,length*4//5))
        t+=length
    if not t:raise ValueError('empty score')
    return events,t+1

def drum_pattern(rows,bpm=120,swing=50,ch=9):
    """4–16 original step lanes. '-'/'x'/'X' = off/normal/accent, '.' soft.
    Each row consists of (GM note, 16-step string); no sample data.
    """
    if not 30<=bpm<=300 or not 50<=swing<=75 or not 0<=ch<16:raise ValueError('pattern setup')
    events=[];step=60000/(4*bpm)
    for note,pattern in rows:
        if not 0<=note<=127 or len(pattern)!=16 or set(pattern)-set('-xX.'):raise ValueError('pattern')
        for i,hit in enumerate(pattern):
            if hit=='-':continue
            t=int(i*step+(2*swing/100-1)*step*(i%2))
            events+=note_events(t,ch,note,max(1,int(step/5)),{'.':55,'x':92,'X':120}[hit])
    return events,round(16*step)

def rd6_voices():
    """The RD-6 hardware note table comes from the shared device profile."""
    from midi_profiles import load
    return tuple((v['label'],v['note']) for v in load()['RD6']['voice_notes'])

def rd6_grid(lanes,bpm=120,swing=50):
    """Eight editable 16-step trigger lanes, RD-6 receive channel 10.

    One MIDI slot per cell: Note On for hits; explicit Note Off for rests.
    MUS1 releases a previously active key before retrigger, at the next
    empty slot or at stop/loop/completion. 128 events fit the existing ABI.
    Designed for the RD-6's percussion voices, not for pitched sustained
    instruments needing an independently timed note gate.
    Returns events, duration and a step-major array of velocities.
    """
    voices=rd6_voices()
    levels={'-':0,'.':55,'x':92,'X':120}
    if (len(lanes)!=len(voices) or not 30<=bpm<=300 or not 50<=swing<=75
        or any(len(lane)!=16 or set(lane)-levels.keys() for lane in lanes)):
        raise ValueError('RD-6 grid')
    events=[];grid=[];step=60000/(4*bpm)
    for i in range(16):
        t=int(i*step+(2*swing/100-1)*step*(i%2))
        for (_,note),lane in zip(voices,lanes):
            velocity=levels[lane[i]]
            grid.append(velocity)
            events.append(Event(t,0x99 if velocity else 0x89,note,velocity))
    return events,round(16*step),bytes(grid)


class Terminal:
    """Existing WF1 connectors; no direct UART or parallel network stack."""
    ANSI=86
    NETWORK=130
    POLL=60
    KEY=77
    CLOSE=62

    @staticmethod
    def bind(a,buffer,capacity=48):
        bus.bind(a,buffer,capacity,'ansi_telnet','network_terminal','net_poll','terminal_key','net_close')
