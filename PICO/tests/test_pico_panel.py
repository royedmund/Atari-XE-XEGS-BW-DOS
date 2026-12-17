"""Check generated load segments, ANTIC geometry and 6502 progress writes."""
import struct
from importlib import import_module
from test_pico_ui import ASM, execute
import pico_panel as panel
import build_wifi


def check(data):
    m = bytearray(65536)
    used = set()
    assert data[:2] == b'\xff\xff'
    pos = 2
    while pos < len(data):
        start, end = struct.unpack_from('<HH', data, pos)
        span = range(start, end+1)
        assert span and used.isdisjoint(span)
        used.update(span)
        pos += 4
        m[start:end+1] = data[pos:pos+len(span)]
        pos += len(span)
    assert pos == len(data)
    assert m[0x8400:0x8403] == bytes([0x70]*3)
    rows = []
    height = rules = 0
    for pc in range(0x8403,0x8600,3):
        op, addr = struct.unpack_from('<BH',m,pc)
        if op == 0x41:
            assert addr == 0x8400
            break
        if op == 0x42:
            assert 0x8000 <= addr <= 0x8000+23*40 and (addr-0x8000)%40 == 0
            rows.append(addr)
            height += 8
        else:
            assert op == 0x4f and addr in (panel.LINES,panel.LINES+80)
            rules += addr == panel.LINES+80
            height += 1
    else:
        raise AssertionError('missing jump')
    assert rows[0] == 0x8000 and len(rows)==len(set(rows))
    assert height == 192 and rules >= 2
    for glyph,value in ((panel.LEFT,192),(panel.RIGHT,3)):
        start = panel.FONT+glyph*8
        assert m[start:start+8] == bytes([value]*8)


def test_layouts():
    for name in ('axiom','axiom_rec','axiom_studio','piano','midimon','mididev',
                 'gaia_diag','wifisync','picobus','picoupd'):
        build = import_module('build_'+name).build
        for args in ([(),(True,)] if name in ('gaia_diag','wifisync') else [()]):
            data = build(*args)
            check(data[0] if isinstance(data,tuple) else data)
    for name,op in build_wifi.APPS.items():
        if op != 4:
            check(build_wifi.build(name))


def test_meter():
    for percent in range(101):
        a = ASM(0x3000)
        p = panel.Panel(a,0x8000,((1,),(2,)))
        p.progress(1,2,0x2000,100,width=24)
        cpu = execute(a,p,percent)
        n = percent*24//100
        assert cpu.memory[0x802a:0x8044] == (
            [panel.CAP_L]+[panel.FILL+8]*n+[panel.FILL]*(24-n)+[panel.CAP_R])


if __name__ == '__main__':
    test_layouts()
    test_meter()
    print('PASS 17 dashboards and 101 progress values')
