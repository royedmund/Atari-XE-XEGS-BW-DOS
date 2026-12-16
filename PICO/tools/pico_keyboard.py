"""Shared five-octave 61-key keyboard. C4 is MIDI note 60."""
WIDTH=320
HEIGHT=96
STRIDE=40
KEY_FIRST=36
KEY_LAST=96
WHITE_KEYS=tuple(n for n in range(KEY_FIRST,KEY_LAST+1) if n%12 in (0,2,4,5,7,9,11))
BLACK_KEYS=tuple(n for n in range(KEY_FIRST,KEY_LAST+1) if n not in WHITE_KEYS)
KEY_X={n:16+8*i for i,n in enumerate(WHITE_KEYS)}
BLACK_X={n:KEY_X[n+1]-2 for n in BLACK_KEYS}
SMALL={
 "A":("010","101","111","101","101"),"B":("110","101","110","101","110"),
 "C":("111","100","100","100","111"),"D":("110","101","101","101","110"),
 "E":("111","100","110","100","111"),"F":("111","100","110","100","100"),
 "G":("111","100","101","101","111"),"2":("110","001","010","100","111"),
 "3":("110","001","010","001","110"),"4":("101","101","111","001","001"),
 "5":("111","100","110","001","110"),
 "6":("111","100","111","101","111"),"7":("111","001","010","010","010"),
}
def keyboard_bitmap(target=None):
    """320x96, MSB first. All 61 keys, white-key names and high-contrast cue.
    Draw only actual visible white-key faces; black keys always occlude them.
    """
    p=bytearray(WIDTH*HEIGHT)
    def rect(x,y,w,h,v):
        assert 0<=x<=WIDTH-w and 0<=y<=HEIGHT-h
        for j in range(y,y+h):p[j*WIDTH+x:j*WIDTH+x+w]=bytes([v])*w
    def small(x,y,label):
        for i,c in enumerate(label):
            for j,line in enumerate(SMALL[c]):
                for k,b in enumerate(line):
                    if b=="1":p[(y+j)*WIDTH+x+4*i+k]=1
    for i,(n,x) in enumerate(KEY_X.items()):
        rect(x+1,4,7,72,1)
        rect(x+2,74,5,1,0)
        name="CDEFGAB"[i%7]
        small(x+1 if name=="C" else x+3,78,name+str(n//12-1) if name=="C" else name)
        if n==target:
            rect(x+2,6,5,67,0)
            for y in range(8,71):
                for xx in range(x+3,x+6):p[y*WIDTH+xx]=int((xx+y)%5<2)
    for n,x in BLACK_X.items():
        rect(x,4,5,44,0)
        rect(x+1,5,3,41,1)
        if n!=target:rect(x+2,5,1,40,0)
    if target is not None:
        centre=KEY_X[target]+4 if target in KEY_X else BLACK_X[target]+2
        for j in range(4):rect(centre-j,85+j,2*j+1,1,1)
        rect(centre-1,89,3,6,1)
    return bytes(sum(p[y*WIDTH+x+i]<<(7-i) for i in range(8))
                 for y in range(HEIGHT) for x in range(0,WIDTH,8))
