from pathlib import Path
import struct
def demo(raw):
    tr=bytearray()
    def add(t,*msg):tr.extend((t,*msg))
    # Program numbers on wire, zero-based. Second melody is a flute.
    add(0,0xc1 if raw else 0xc0,73)
    for n,gm in enumerate([0,1,4,5,6,24,48,61,52,32,33,36]):
        c=0 if raw else 4
        add(0,192+c,n if raw else gm)
        for j,note in enumerate([60,64,67,72]):
            k=note-(24 if n>=9 else 0)
            drum=[36,42,40 if raw else 38,46][j]
            add(8,144+c,k,84)
            add(0,153,drum,93)
            if j==2:add(0,145 if raw else 144,79,62)
            add(12,137,drum,0)
            add(68,128+c,k,0)
            if j==2:add(0,129 if raw else 128,79,0)
            add(8,255,1,0)
    add(0,255,47,0)
    return struct.pack('>4sIHHH4sI',b'MThd',6,0,1,96,b'MTrk',len(tr))+tr

def roland():
    track = bytearray()
    for c in range(1,16):
        if c==9:
            continue
        for a,b in [(7,95),(11,110),(10,64)]:
            track.extend([0,176+c,a,b])
        track.extend([0,192+c,56])
        for note in [60,64,67,72]*(4 if c==1 else 1):
            track.extend([0,144+c,note,85,96,128+c,note,0])
    track.extend([0,255,47,0])
    return struct.pack('>4sIHHH4sI',b'MThd',6,0,1,96,b'MTrk',len(track))+track

def write(root):
    for folder,name,data in [('PATCH','PATCH12',demo(True)),('MULTI','AUTO12',demo(False)),('ROLAND','SC55TEST',roland())]:
        target=root/folder
        target.mkdir(exist_ok=True,parents=True)
        (target/(name+'.MID')).write_bytes(data)

if __name__=='__main__':
    import sys
    write(Path(sys.argv[1]))
