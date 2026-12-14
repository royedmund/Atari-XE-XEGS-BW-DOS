"""Read-only SpartaDOS/BW-DOS filesystem over a sector provider.
No allocation, write, repair or format functionality. Reject malformed maps.
Format reference: https://atari.fox-1.nl/disk-formats-explained/#spartados
"""
from dataclasses import dataclass
import re

def le(b,o,n=2):return int.from_bytes(b[o:o+n],"little")
@dataclass(frozen=True)
class Entry:
    name:str
    map:int
    size:int
    directory:bool
    protected:bool

class Volume:
    def __init__(self,read,sectors,sector_size):
        if sector_size not in (128,256) or not 4<=sectors<=65535:raise ValueError("Unsupported geometry")
        self.read=read;self.sectors=sectors;self.ss=sector_size;self.cache={}
        b=self.sector(1)
        self.root=le(b,9);self.total=le(b,11);self.free=le(b,13)
        if self.total!=sectors or b[31]!=(sector_size&255) or b[32] not in (0x20,0x21) or not 4<=self.root<=sectors or self.free>sectors:
            raise ValueError("Not a supported BW-DOS/SpartaDOS 2.x volume")
        self.volume=b[22:30].decode("ascii","replace").rstrip()
    def sector(self,n):
        if not 1<=n<=self.sectors:raise ValueError("Sector out of bounds")
        if n not in self.cache:
            b=self.read(n)
            if len(b)!=(128 if n<=3 else self.ss):raise ValueError("Wrong sector length")
            self.cache[n]=b
        return self.cache[n]
    def mapped(self,first,size,holes=False):
        if not 0<=size<=0xffffff:raise ValueError("File length out of range")
        if not size:return
        seen=set();data_seen=set();prev=0;remain=size;cur=first
        while remain:
            if cur<4 or cur in seen or cur in data_seen:raise ValueError("Invalid or cyclic map")
            seen.add(cur);m=self.sector(cur)
            if le(m,2)!=prev:raise ValueError("Invalid previous map")
            for o in range(4,self.ss,2):
                n=le(m,o);count=min(remain,self.ss)
                if n==0:
                    if not holes:raise ValueError("Sparse directory")
                    data=bytes(self.ss)
                else:
                    if n<4 or n in seen or n in data_seen:raise ValueError("Invalid or repeated data sector")
                    data_seen.add(n);data=self.sector(n)
                yield data[:count];remain-=count
                if not remain:return
            prev,cur=cur,le(m,0)
    def directory(self,map_sector):
        if not 4<=map_sector<=self.sectors:raise ValueError("Invalid directory map")
        m=self.sector(map_sector);first=le(m,4)
        if first<4:raise ValueError("Missing directory data")
        header=self.sector(first);size=le(header,3,3)
        if size<23 or size%23 or size>23*4096:raise ValueError("Unsupported directory length")
        data=b"".join(self.mapped(map_sector,size))
        entries=[];names=set()
        for i in range(23,len(data),23):
            e=data[i:i+23];flags=e[0]
            if not flags:break
            if not flags&8 or flags&16:continue
            base=e[6:14].decode("ascii").rstrip(" ");ext=e[14:17].decode("ascii").rstrip(" ")
            name=base+("."+ext if ext else "")
            if not re.fullmatch(r"[A-Z0-9_]{1,8}(\.[A-Z0-9_]{1,3})?",name):raise ValueError("Unsupported directory filename")
            if name in names:raise ValueError("Duplicate directory name")
            names.add(name)
            entry=Entry(name,le(e,1),le(e,3,3),bool(flags&32),bool(flags&1))
            if (entry.directory or entry.size) and not 4<=entry.map<=self.sectors:raise ValueError("Invalid entry map")
            entries.append(entry)
        return entries
    def resolve(self,parts):
        current=self.root;seen={current}
        for part in parts:
            entry=next((e for e in self.directory(current) if e.name==part and e.directory),None)
            if entry is None or entry.map in seen:raise ValueError("Invalid directory path")
            current=entry.map;seen.add(current)
        return self.directory(current)
    def file(self,entry):
        if entry.directory:raise ValueError("Select a file, not a directory")
        return self.mapped(entry.map,entry.size,holes=True)
