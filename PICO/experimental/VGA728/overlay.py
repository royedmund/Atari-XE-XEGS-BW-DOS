"""Apply after VGA723, VGAPLAY, VGA726 and VGAMUSIC in a disposable checkout."""
from pathlib import Path
root=Path(__file__).resolve().parents[2]/'firmware/wifi'
p=root/'vga.c'
s=p.read_text()
assert s.count('#include "radon.h"')==1
s=s.replace('#include "radon.h"','#include "font_vt100.h"')
a=s.index('/* DEC special graphics occupy')
b=s.index('// Ten pixels per word.',a)
s=s[:a]+'''/* All VGA applications use the generated 8x16 VT100-style font.
 * ASCII, DEC graphics, banners and player labels share the same bitmap. */
static inline unsigned glyph(unsigned g,unsigned y){
    return font_vt100[g][y];
}
'''+s[b:]
s=s.replace('radon[text[col]-32][y]','glyph((unsigned char)text[col]-32,y)')
assert 'radon' not in s
assert '0.7.27' in s
p.write_text(s.replace('0.7.27','0.7.28'))
p=root/'player.inc'
s=p.read_text()
assert '0.7.27' in s
p.write_text(s.replace('0.7.27','0.7.28'))
