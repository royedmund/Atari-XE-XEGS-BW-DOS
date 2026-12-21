"""PICO UI — build-time primitives for RAM-resident Atari 6502 applications."""
import re

BLUE = 0x82
INK = 0x9e
PALETTE = ((0x2c5, INK), (0x2c6, BLUE), (0x2c8, BLUE))
BAR_WIDTH = 16
EMPTY, FULL = '.', '#'  # ASCII console transfer tools
SOLID_SCREEN = 0x80  # inverse space in ANTIC 2 screen memory (ATASCII $A0)


def codes(s):
    if any(not 32 <= ord(c) <= 95 for c in s):
        raise ValueError(s)
    # ANTIC text memory uses screen codes. A space becomes zero and A
    # becomes 33. Send the original text to CIO, which expects ATASCII.
    return bytes(ord(c)-32 for c in s)


def title(name, version):
    left = ' PICO  /  ' + name
    right = ' ' + version + ' '
    if len(left) + len(right) > 39:
        raise ValueError(name)
    return bytes(c | 128 for c in codes(left.ljust(40-len(right)) + right))


def options(s):
    """Inverse key legends, preserving column positions and existing shortcuts."""
    data = bytearray(codes(s))
    for match in re.finditer(r'(?<!\S)(?:SELECT|ESC/R|ESC|SPACE|RETURN|-/=|</>|[-=]|\+/-|[A-Z1-3])(?= )', s):
        for i in range(*match.span()):
            data[i] |= 128
    return bytes(data)


def display(screen, dl, bitmap=None, bottom=6, height=96):
    # Load Memory Scan tells ANTIC where to start fetching the next block.
    # A block cannot wrap across a 4 KiB boundary without a new address.
    def lms(mode, addr, lines):
        if lines < 1 or addr % 4096 + lines*40 > 4096:
            raise ValueError('ANTIC display memory crosses a 4 KiB boundary')
        return [mode | 64, addr & 255, addr >> 8] + [mode]*(lines-1)
    data = [0x70]*3
    if bitmap is None:
        data += lms(2, screen, 24)
    else:
        data += lms(2, screen, 6) + lms(15, bitmap, height) + lms(2, screen+40*bottom, 6)
    # Jump and wait for vertical blank, then repeat from dl next frame.
    data += [0x41, dl & 255, dl >> 8]
    if dl % 1024 + len(data) > 1024:
        raise ValueError('ANTIC list crosses a 1 KiB boundary')
    return bytes(data)


def thresholds(width, maximum):
    if not 1 <= width <= maximum <= 255:
        raise ValueError('invalid meter range')
    # Round up so no segment lights before its threshold. The final
    # segment requires exactly maximum, even when steps are uneven.
    return bytes((i*maximum+width-1)//width for i in range(1,width+1))


class UI:
    """One instance per XEX. No zero page, runtime loader, or interrupt hooks."""
    def __init__(self, asm, screen):
        self.a, self.screen, self.pool = asm, screen, {}

    def text(self, row, col, value):
        data = codes(value) if isinstance(value,str) else bytes(value)
        if not (0 <= row < 24 and 0 <= col <= 40-len(data)):
            raise ValueError((row,col,value))
        addr = self.screen + row*40 + col
        a = self.a
        if len(data) <= 4:
            for i,v in enumerate(data):
                a.i(0xa9,v)
                a.a(0x8d,addr+i)
            return
        # Keep X/Y intact, clobber A and flags. Use absolute indexed loads to avoid ZP.
        label = self.pool.setdefault(data, 'ui_string_'+str(len(self.pool)))
        loop = 'ui_copy_'+str(len(a.b))
        a.e(0x8a,0x48)
        a.i(0xa2,0)
        a.label(loop)
        a.a(0xbd,label)
        a.a(0x9d,addr)
        a.e(0xe8)
        a.i(0xe0,len(data))
        a.r(0xd0,loop)
        a.e(0x68,0xaa)

    def finish(self):
        for data,label in self.pool.items():
            self.a.label(label)
            self.a.e(*data)
        return self.a.finish()

    def frame(self, clock):
        a = self.a
        a.label('frame')
        a.a(0xad,clock)
        a.label('frame_wait')
        a.a(0xcd,clock)
        a.r(0xf0,'frame_wait')
        a.e(0x60)

    def hexbyte(self):
        # A -> X (high digit), A (low digit). Y and flags clobbered.
        a = self.a
        a.label('hexbyte')
        a.e(0x48,0x4a,0x4a,0x4a,0x4a,0xaa)
        a.a(0xbd,'ui_hex')
        a.e(0xaa,0x68)
        a.i(0x29,15)
        a.e(0xa8)
        a.a(0xb9,'ui_hex')
        a.e(0x60)
        a.label('ui_hex')
        a.e(*codes('0123456789ABCDEF'))

    def progress(self, row, col, source, maximum, width=BAR_WIDTH, *, glyphs=(59,14,SOLID_SCREEN,61)):
        """Emit a bounded bar. Caller provides completed count in absolute RAM."""
        if not (0 <= col <= 40-width-2 and 0 <= row < 24):
            raise ValueError('bar outside screen')
        a = self.a
        tag = 'ui_bar_'+str(len(a.b))
        left, empty, full, right = glyphs
        self.text(row,col,bytes([left]))
        self.text(row,col+width+1,bytes([right]))
        a.i(0xa2,0)
        a.label(tag)
        a.a(0xad,source)
        a.a(0xdd,tag+'_limits')
        a.i(0xa9,empty)
        a.r(0x90,tag+'_write')
        a.i(0xa9,full)
        a.label(tag+'_write')
        a.a(0x9d,self.screen+40*row+col+1)
        a.e(0xe8)
        a.i(0xe0,width)
        a.r(0xd0,tag)
        a.a(0x4c,tag+'_end')
        a.label(tag+'_limits')
        a.e(*thresholds(width,maximum))
        a.label(tag+'_end')


def console_text(screen_codes):
    """Convert PICO UI uppercase screen codes to ATASCII, retaining inverse video."""
    if any((c & 127) >= 64 for c in screen_codes):
        raise ValueError('expected screen codes for ASCII 32-95')
    return bytes(c + 32 for c in screen_codes).decode('latin1')


def console_title(name,version):
    """ATASCII E: variant within the default 38-column editor margins."""
    return (' PICO / '+name).ljust(31)+version.rjust(5)


def console_progress():
    return ('COPY ['+EMPTY*BAR_WIDTH+'] 0000000 B').encode('ascii')

# CH raw keyboard codes. Use these in list navigation, outside text entry.
NAV_UP = (0x0e, 0x8e)    # minus, Ctrl-minus (up)
NAV_DOWN = (0x0f, 0x8f)  # equals, Ctrl-equals (down)
def vertical_keys(previous, following):
    return [(key,previous) for key in NAV_UP]+[(key,following) for key in NAV_DOWN]

NAV_LEFT = (0x06, 0x86)   # plus, Ctrl-plus
NAV_RIGHT = (0x07, 0x87)  # asterisk, Ctrl-asterisk

def navigation_keys(up, down, left, right, *, atascii=False):
    """Return (key, action) pairs for CH or CIO K: outside text entry."""
    groups = ((28, ord('-')), (29, ord('=')), (30, ord('+')), (31, ord('*'))) if atascii else (
        NAV_UP, NAV_DOWN, NAV_LEFT, NAV_RIGHT)
    return [(key, action) for keys, action in zip(groups, (up, down, left, right)) for key in keys]

# Use CH before CIO translates shifted punctuation in command mode.
SHIFT_EQUALS = NAV_DOWN[0] | 0x40
SHIFT_STAR = NAV_RIGHT[0] | 0x40
