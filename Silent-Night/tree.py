"""ANTIC 4 tree tiles adapted from the Christmas Special player.
Each digit in a glyph is a two-bit pixel. Colour 3 selects PF3 when
bit 7 of the screen byte is set. The footer uses ANTIC 2 text.
"""
from pathlib import Path
WIDTH = [17,16,14,12,10,13,12,10,8,7,9,7,5,4,2]

def art():
    bars,dl=0x7400,0x7300
    chars=bytearray(Path("letters.bin").read_bytes()+bytes(512))
    scene=bytearray(960)
    display=bytearray([112]*3)
    def glyph(n,rows):
        chars[n*8:n*8+8]=bytes(int(row,4) for row in rows)
    glyph(0,['0000']*8)
    glyph(64,'0001 0011 0101 1011 0111 1110 0100 1000'.split())
    glyph(65,'1000 1100 1010 1101 1110 0111 0010 0001'.split())
    glyph(66,'0110 1331 1331 0110 1011 1110 0101 1010'.split())
    glyph(67,'0110 1221 1221 0110 1011 1110 0101 1010'.split())
    glyph(68,'0030 0330 3333 3223 3223 3333 0330 0300'.split())
    glyph(69,'0000 0000 0000 0200 0000 0000 0000 0000'.split())
    glyph(70,'0000 0300 0300 3330 0300 0300 0000 0000'.split())
    glyph(71,'2222 2112 2112 2112 2112 2112 2112 2222'.split())
    glyph(72,'0000 0000 0000 0000 0000 0022 2222 2222'.split())
    glyph(73,'0000 0000 0000 0000 2200 2222 2222 2222'.split())
    glyph(74,'0000 3003 0330 3333 0000 0000 0000 0000'.split())
    glyph(75,'3333 3333 3333 3333 3333 3333 3333 3333'.split())
    glyph(76,'2222 2222 2222 2222 2222 2222 2222 2222'.split())
    glyph(77,'2202 2202 2202 2202 2202 2202 2202 2202'.split())
    glyph(78,'3323 3323 3323 3323 3323 3323 3323 3323'.split())
    for y in range(24):
        addr=bars+y*40
        display.extend([0x42 if y==23 else 0x44,addr&255,addr>>8])
        if y<21:
            for x in range(40):
                if (x*37+y*17+x*y)%43<3:
                    scene[40*y+x]=69 if (x+y)%3 else 198
    # Rasterise a five-point topper into 6 by 4 characters.
    from math import cos,sin,pi
    pts=[(11.5+r*cos(i*pi/5-pi/2),16+1.4*r*sin(i*pi/5-pi/2))
         for i in range(10) for r in [11 if i%2==0 else 5]]
    def inside(x,y):
        return sum((b>y)!=(d>y) and x<(c-a)*(y-b)/(d-b)+a
                   for (a,b),(c,d) in zip(pts,pts[1:]+pts[:1]))%2
    for i in range(24):
        u,v=i%6,i//6
        glyph(80+i,[''.join('3' if inside(4*u+x,8*v+y) else '0'
                            for x in range(4)) for y in range(8)])
        chars[8*(104+i):8*(105+i)]=bytes(b & 0xaa for b in chars[8*(80+i):8*(81+i)])
        scene[v*40+17+u]=208+i
    for y in (19,20,21):
        scene[y*40+18:y*40+22]=bytes([71]*4)
    for x in (5,11,25,31):
        scene[19*40+x+1]=202
        for y in (20,21):
            scene[y*40+x:y*40+x+4]=bytes([203,206,203,203] if x in (5,25) else [76,77,76,76])
    scene[880:920]=bytes([72,73]*20)

    # Fifteen repeating ornament tiles. The player edits one tile in
    # character RAM per event, lighting a complete row with eight stores.
    for row,width in enumerate(WIDTH):
        for x in range(width):
            for side in (0,1):
                col=20+x if side else 19-x
                tile=64+side
                if (row+x)%3==0:
                    tile=128+row+1
                elif (row+x)%5==0:
                    tile=196 if row%2 else 67
                scene[40*(18-row)+col]=tile
        chars[(1+row)*8:(2+row)*8]=chars[66*8:67*8]
    display.extend([65,dl&255,dl>>8])
    return bytes(display),bytes(scene),bytes(chars)
