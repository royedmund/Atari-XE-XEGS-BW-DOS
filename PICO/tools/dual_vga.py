"""Native GFX1 row generator. Each update is an absolute 80-column write."""
from pico_media import Canvas, WHITE, BLACK, BLUE, GREEN, CYAN
import pico_protocol as api

class Rows:
    def __init__(self,a,buf):
        self.a=a
        self.buf=buf
        self.packets=[]
    def row(self,y,s,fg=WHITE,bg=BLACK):
        a=self.a
        tag='packet'+str(len(self.packets))
        self.packets.append((tag,Canvas.text(y,0,s.ljust(80),fg,bg)))
        # Emit LDX #83 followed by LDA/STA, DEX, BPL. This copies all 84
        # bytes backwards including index zero. The caller can then replace
        # selected characters at buf+4 before send() emits the SIO call.
        a.i(0xa2,83)
        a.label(tag+'copy')
        a.a(0xbd,tag)
        a.a(0x9d,self.buf)
        a.e(0xca)
        a.r(0x10,tag+'copy')
    def send(self):
        self.a.a(0x20,'api_vga_text')
    def line(self,*args):
        self.row(*args)
        self.send()
    def finish(self,*extra):
        # Place row templates after the executable path. Each copy loop
        # refers forward to its template by label until ASM.finish().
        for tag,p in self.packets:
            self.a.label(tag)
            self.a.e(*p)
        api.bind(self.a,self.buf,128,'vga_gfx_probe','vga_gfx_open','vga_gfx_close','vga_text',*extra)

def synth(a,screen,reply):
    from build_gaia_view import EDIT_OFFSETS
    b=0x6e00
    v=Rows(a,b)
    L,E,A,I,R=a.label,a.e,a.a,a.i,a.r
    def put(p,x):I(0xa9,x);A(0x8d,p)
    def js(p):A(0x20,p)
    def copy(row,start,n,col):
        tag='sc'+str(len(v.packets))
        I(0xa2,n-1);L(tag);A(0xbd,screen+row*40+start)
        # Strip inverse video and convert the panel's 0..63 screen codes
        # to printable ASCII. Leave the four-byte VGA header intact.
        I(0x29,63);E(0x18);I(0x69,32);A(0x9d,b+4+col);E(0xca);R(0x10,tag)
    # Only a successful open with the active flag set gives us ownership.
    # Do not close someone else's VGA session on an early exit.
    L('vclose');A(0xad,'owned');R(0xf0,'closed');js('api_vga_gfx_close');L('closed');E(0x60)
    L('vpaint')
    js('api_vga_gfx_open');R(0xd0,'openok');E(0x60)
    L('openok');A(0xad,b+5);R(0xd0,'draw');E(0x60)
    L('draw');put('owned',1)
    v.line(0,'  MIDISYN    /    ROLAND GAIA SH-01                        VGA8   |   GAIA 1.1',WHITE,BLUE)
    v.row(2,' '*46+'TEMPORARY PATCH   /   3 TONES',CYAN);copy(1,0,40,2);v.send()
    v.row(3,' '*46+'1  2  3    SELECT TONE');copy(2,0,23,2);v.send()
    v.line(5,'  PARAMETER                 RAW      RANGE                              127',WHITE,BLUE)
    I(0xa9,0);A(0x8d,'idx')
    L('param');js('paint_one');A(0xee,'idx');A(0xad,'idx');I(0xc9,13);R(0xd0,'param');A(0x4c,'footer')
    L('paint_one')
    v.row(6,'')
    A(0xad,'idx');E(0x18);I(0x69,6);A(0x8d,b)
    A(0xad,'cache');R(0xd0,'valid');A(0x4c,'sendrow')
    L('valid');A(0xad,'idx');A(0xcd,'field');R(0xd0,'normalrow')
    put(b+3,BLUE);put(b+5,62)
    L('normalrow');A(0xad,'idx');E(0x0a,0x0a,0x0a,0x0a,0xaa);I(0xa0,0)
    L('pname');A(0xbd,'edit_names');E(0x18);I(0x69,32);A(0x99,b+8);E(0xe8,0xc8);I(0xc0,16);R(0xd0,'pname')
    A(0xae,'idx');A(0xbd,'edit_offsets');E(0xaa);A(0xbd,reply+10);E(0x48);js('dec')
    for op,col in [(None,30),(0x8a,29),(0x98,28)]:
        if op:E(op)
        E(0x18);I(0x69,32);A(0x8d,b+4+col)
    E(0x68);A(0xae,'idx');R(0xf0,'sendrow')
    E(0x18);I(0x69,3);E(0x4a,0x4a,0xaa)
    L('bar');I(0xe0,0);R(0xf0,'sendrow');I(0xa9,35);A(0x9d,b+40);E(0xca);A(0x4c,'bar')
    L('sendrow');v.send();E(0x60)
    L('footer')
    v.row(20,'',GREEN);copy(8,0,40,2);v.send()
    v.line(22,'  - / =   MOVE FIELD       < / >   CHANGE VALUE       U   UNDO     R   REVERT')
    v.line(24,'  B   BACK UP 39 CONTROLS      L   LOAD FROM D4:GAIA.BAK       Y   CONFIRM')
    v.line(26,'  K   ATARI KEYBOARD / ENVELOPES              RETURN   READ CURRENT PATCH',CYAN)
    v.line(29,'  GAIA   /   VERIFIED EDITS ONLY                                    ESC   EXIT',WHITE,BLUE)
    E(0x60)
    for tag in ('owned','idx','heartbeat'):L(tag);E(0)
    v.finish()
