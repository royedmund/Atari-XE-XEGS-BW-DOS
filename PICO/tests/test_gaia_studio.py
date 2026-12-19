"""Mocked STICK0/PORTA tests; no claim of physical input compatibility."""
from test_gaia_library import CPU

def test_all():
    c=CPU(studio=True);c.m[0x278]=15;c.at_key()
    def poll(addr,value):
        c.m[addr]=value;c.step();c.at_key()
    def field():return c.m[c.labels['field']]
    def tone():return c.m[c.labels['tone']]
    assert 'GAIASTUDIO' in c.line(0) and '0.2' in c.line(0) and field()==1 and tone()==1
    poll(0x278,7);assert field()==2
    poll(0x278,7);assert field()==2 # no repeats while held
    poll(0x278,15);poll(0x278,11);assert field()==1
    poll(0x278,15);poll(0x278,13);assert tone()==2
    poll(0x278,15);poll(0x278,14);assert tone()==1
    poll(0x278,15)
    # Mouse disabled by default; a complete Gray cycle moves nothing.
    for nibble in (1,3,2,0):poll(0xd300,nibble<<4)
    assert field()==1
    c.key(0x25);assert 'M MOUSE ON' in c.line(10)
    for nibble in (1,3,2,0):poll(0xd300,nibble<<4)
    assert field()==2
    for nibble in (2,3,1,0):poll(0xd300,nibble<<4)
    assert field()==1
    for nibble in (4,12,8,0):poll(0xd300,nibble<<4)
    assert tone()==2
    for nibble in (8,12,4,0):poll(0xd300,nibble<<4)
    assert tone()==1
    c.key(0x15)
    for nibble in (1,3,2,0):poll(0xd300,nibble<<4)
    poll(0x278,7);assert c.disk is None and c.m[c.labels['lib_pending']]==1
    c.key(12);assert c.disk is None and not c.edits
    c.key(0x25);assert 'M MOUSE OFF' in c.line(10)
    c.key(55);assert c.edits==[(0,12,65)]
    c.m[0x2fc]=28;c.run_to();assert c.exited
    print('PASS GAIASTUDIO: keyboard, joystick edges, quadrature focus, disabled mouse, no input-generated writes, confirmation and exit')
if __name__=='__main__':test_all()
