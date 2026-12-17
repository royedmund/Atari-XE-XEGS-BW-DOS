"""Build the 192-scanline dashboard. No DLI or runtime font copying."""
from pathlib import Path

FONT = 0x8800
LINES = 0x8600
ROWS = (0,13,26,41,51,60,69,78,87,96,105,117,129,144,158,170,182)
RULES = (37,114,140,154,191)
LEFT, RIGHT, DIVIDER, PLAY, CAP_L, CAP_R, FILL = range(64,71)


def artwork():
    font = bytearray((Path(__file__).resolve().parents[1]/'midimon'/'font.fnt').read_bytes())
    assert len(font) == 1024
    def glyph(code, data):
        font[8*code:8*code+8] = bytes(data)
    glyph(LEFT, [192]*8)
    glyph(RIGHT, [3]*8)
    glyph(DIVIDER, [24]*8)
    glyph(PLAY, [0x80,0xe0,0xf8,0xfe,0xfe,0xf8,0xe0,0x80])
    for code, fill in [(CAP_L,192),(CAP_R,3)] + [(FILL+i,256-(256>>i)) for i in range(9)]:
        glyph(code,[255]+[fill]*6+[255])

    lines = bytearray(120)
    lines[0] = lines[40] = 192
    lines[39] = lines[79] = 3
    lines[62] = 24
    lines[80:] = bytes([255]*40)
    return lines, font


def assets(screen, dl):
    lines,font = artwork()
    display = bytearray([0x70]*3)
    y = 0
    while y < 192:
        if y in ROWS:
            mode, addr = 0x42, screen+40*ROWS.index(y)
            y += 8
        else:
            offset = 80 if y in RULES else 40 if 37<y<114 else 0
            mode, addr = 0x4f, LINES+offset
            y += 1
        display.extend((mode,addr&255,addr>>8))
    display.extend((0x41,dl&255,dl>>8))
    assert dl+len(display)<=LINES
    return display,lines,font
