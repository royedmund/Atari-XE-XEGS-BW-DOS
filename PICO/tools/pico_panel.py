"""JUKEBOX-style 40-column panels. Layout and glyphs are built on the host."""
from asm6502 import seg
import pico_ui as ui
from jukebox_layout import FONT, LEFT, RIGHT, CAP_L, CAP_R, FILL, artwork, LINES

PALETTE = ((0x2c5,ui.INK),(0x2c6,0x82),(0x2c8,0x82))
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
