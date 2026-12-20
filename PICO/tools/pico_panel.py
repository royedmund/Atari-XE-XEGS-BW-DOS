"""JUKEBOX-style 40-column panels. Layout and glyphs are built on the host."""
from asm6502 import seg
import pico_ui as ui
from jukebox_layout import FONT, LEFT, RIGHT, CAP_L, CAP_R, FILL, artwork, LINES

PALETTE = ui.PALETTE
SEGMENT = 80


class Panel(ui.UI):
    """Groups of logical screen rows separated by a single ANTIC F rule.

    The application continues to address rows in its original 40x24 buffer.
    Only rows listed in the groups consume scanlines. No interrupts required.
    """
    def __init__(self, asm, screen, groups):
        super().__init__(asm, screen)
        self.groups = groups
        self.rows = [r for group in groups for r in group]
        assert len(set(self.rows)) == len(self.rows)
        assert all(1 <= r <= 23 for r in self.rows)

    def rails(self, rows):
        for col, glyph in ((0, LEFT), (39, RIGHT)):
            self.a.i(0xa9, glyph)
            for row in rows:
                self.a.a(0x8d, self.screen+40*row+col)

    def text(self, row, col, value):
        if row == 0:
            assert col == 0 and len(value) == 40
            self.rails(self.rows)
            value = bytes(v|128 for v in value)
        elif row not in self.rows or col < 1 or col+len(value)>39:
            raise ValueError((row,col,value))
        super().text(row,col,value)

    def segments(self, dl):
        # Reserve one line per rule and distribute spare space over the
        # top and bottom margins of each group and between individual rows.
        spare = 192 - 8*(1+len(self.rows)) - len(self.groups)
        gaps = len(self.rows)+len(self.groups)
        assert spare >= 0
        code = bytearray([0x70]*3)
        def line(mode, addr):
            assert addr % 4096 <= 4096-40
            code.extend((mode, addr&255, addr>>8))
        index = 0
        def gap():
            nonlocal index
            n = (index+1)*spare//gaps - index*spare//gaps
            index += 1
            for _ in range(n):
                line(0x4f, LINES)
        line(0x42, self.screen)
        for group in self.groups:
            gap()
            for row in group:
                line(0x42, self.screen+40*row)
                gap()
            line(0x4f, LINES+80)
        code.extend((0x41,dl&255,dl>>8))
        assert dl%1024+len(code)<=1024 and dl+len(code)<=LINES
        lines, font = artwork()
        font[8*SEGMENT:8*(SEGMENT+1)] = bytes([0]+[0xfc]*6+[0])
        return seg(dl,code)+seg(LINES,lines)+seg(FONT,font)

    def progress(self, row, col, source, maximum, width=ui.BAR_WIDTH):
        """A measured bar with continuous top and bottom edges."""
        super().progress(row,col,source,maximum,width,
                         glyphs=(CAP_L,FILL,FILL+8,CAP_R))

    def velocity(self, row, status, velocity):
        # Only note-on messages have a strike velocity. Event buffer is
        # cleared before each nonempty batch. Never meter active sensing.
        a = self.a
        end = 'velocity_end_'+str(row)
        a.a(0xad,status)
        a.i(0x29,0xf0)
        a.i(0xc9,0x90)
        a.r(0xd0,end)
        a.a(0xad,velocity)
        for i in range(7):
            a.i(0xc9,1+127*i//7)
            a.r(0x90,end)
            a.i(0xa9,SEGMENT)
            a.a(0x8d,self.screen+40*row+32+i)
            if i<6:a.a(0xad,velocity)
        a.label(end)

# Mixed graphics and text keep their existing raster geometry and logical
# screen positions. Use the same typeface, title bands and glyph rules;
# specialist glyphs are allocated after their own keyboard/staff tiles.
RULE = 79
def graphic_font(tiles=(), rule=RULE):
    _, font = artwork()
    if len(tiles)>64 or not 64+len(tiles)<=rule<128:
        raise ValueError("graphic font glyph collision")
    for code,tile in enumerate(tiles,64):
        if len(tile)!=8:raise ValueError("invalid glyph")
        font[code*8:code*8+8]=tile
    font[rule*8:rule*8+8]=bytes((0,0,0,255,255,0,0,0))
    return bytes(font)

class GraphicPanel(ui.UI):
    """For bitmap/character graphics, never change its display geometry."""
    def section(self,row,value):
        self.text(row,0,bytes(c|128 for c in ui.codes(value.center(40))))
    def rule(self,row,code=RULE):
        self.text(row,0,bytes([code])*40)
    def font_segment(self,address,tiles=(),rule=RULE):
        if address%1024:raise ValueError("CHBASE needs aligned font")
        return seg(address,graphic_font(tiles,rule))

def player_display(p, dl):
    # ANTIC F raster strips bridge the gaps between text rows. The frame
    # uses no display-list interrupts and lives outside the sprite data.
    import struct
    raw=bytearray(p.segments(dl))
    lo,hi=struct.unpack_from('<HH',raw)
    strips=bytearray(80)
    for i in (0,40):
        strips[i]=192;strips[i+39]=3
        strips[i+1]=31 if i else 24
        strips[i+18]=248 if i else 24
    strips[42:58]=bytes([255])*16
    y=0
    for offset in range(7,4+hi-lo+1-3,3):
        mode=raw[offset]
        if 39<=y<=105 and mode==0x4f:
            struct.pack_into('<H',raw,offset+1,0x8700+(40 if y in (39,105) else 0))
        y+=8 if mode==0x42 else 1
    assert y==192
    offset=0
    while offset<len(raw):
        start,end=struct.unpack_from('<HH',raw,offset)
        if start==0x8800:
            def glyph(code,rows):
                addr=offset+4+code*8
                raw[addr:addr+8]=bytes(rows)
            # 5x6 glyphs, one per channel in MIDI order 1..9 0 A..F.
            meters=[
                [4,12,4,4,4,14],[14,17,2,4,8,31],[30,1,14,1,1,30],
                [2,6,10,18,31,2],[31,16,30,1,1,30],[14,16,30,17,17,14],
                [31,1,2,4,8,8],[14,17,14,17,17,14],[14,17,17,15,1,14],
                [14,17,17,17,17,14],
                [14,17,17,31,17,17],[30,17,30,17,17,30],[15,16,16,16,16,15],
                [30,17,17,17,17,30],[31,16,30,16,16,31],[31,16,30,16,16,16]]
            for code,bits in enumerate(meters,82):
                glyph(code,[0]+[v<<1 for v in bits]+[0])
            arrow=[0,24,60,126,24,24,24,0]
            glyph(98,arrow);glyph(99,arrow[::-1])
            break
        offset+=5+end-start
    else:raise ValueError('Missing panel font')
    return bytes(raw)+seg(0x8700,strips)
