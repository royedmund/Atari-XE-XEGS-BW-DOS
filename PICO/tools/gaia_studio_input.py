"""Keyboard-equivalent focus navigation; never generates edit/backup/restore keys.

Port 1 joystick, and opt-in experimental quadrature mouse on port 2.
Port 2 directional inputs are grouped as two adjacent quadrature pairs.
Physical mouse compatibility and direction need real-hardware validation.
"""
# Gray sequence 00 -> 01 -> 11 -> 10 -> 00.
QUAD=(0,1,-1,0,-1,0,0,1,1,0,0,-1,0,-1,1,0)

def emit_input(L,E,A,I,R,far,sb,ld,st,js,jmp,text):
    L('studio_toggle');ld('mouse_enabled');I(0x49,1);st('mouse_enabled')
    R(0xf0,'mouse_off')
    js('mouse_sample');st('mouse_past');sb('mouse_x',0);sb('mouse_y',0)
    text(10,26,'ON ');jmp('key')
    L('mouse_off');text(10,26,'OFF');jmp('key')
    L('studio_poll');ld('lib_pending');far(0xd0,'input_none')
    ld(0x278);I(0x29,15);A(0xcd,'stick_past');R(0xf0,'mouse_poll')
    st('stick_past')
    for val,key in ((11,0x0a),(7,0x23)):
        I(0xc9,val);R(0xd0,f'stick{val}');I(0xa9,key);E(0x60);L(f'stick{val}')
    I(0xc9,14);far(0xf0,'tone_previous')
    I(0xc9,13);far(0xf0,'tone_next')
    L('mouse_poll');ld('mouse_enabled');far(0xf0,'input_none')
    js('mouse_sample');A(0xcd,'mouse_past');far(0xf0,'input_none');st('mouse_now')
    # Horizontal pair: old low 2 bits << 2 | current low 2 bits.
    ld('mouse_past');I(0x29,3);E(0x0a,0x0a);st('mouse_pair')
    ld('mouse_now');I(0x29,3);A(0x0d,'mouse_pair');E(0xaa);A(0xbd,'quad');E(0x18);A(0x6d,'mouse_x');st('mouse_x')
    # Vertical pair: old bits 2/3 | new bits 2/3 shifted down.
    ld('mouse_past');I(0x29,12);st('mouse_pair')
    ld('mouse_now');E(0x4a,0x4a);A(0x0d,'mouse_pair');E(0xaa);A(0xbd,'quad');E(0x18);A(0x6d,'mouse_y');st('mouse_y')
    ld('mouse_now');st('mouse_past')
    for axis,direction,key in (('x',4,0x23),('x',252,0x0a),('y',4,None),('y',252,None)):
        ld(f'mouse_{axis}');I(0xc9,direction);R(0xd0,f'quad{axis}{direction}')
        sb(f'mouse_{axis}',0)
        if key is not None:I(0xa9,key);E(0x60)
        else:jmp('tone_next' if direction==4 else 'tone_previous')
        L(f'quad{axis}{direction}')
    L('input_none');I(0xa9,255);E(0x60)
    L('tone_previous');A(0xae,'tone');A(0xbd,'prev_tone');E(0x60)
    L('tone_next');A(0xae,'tone');A(0xbd,'next_tone');E(0x60)
    L('mouse_sample');ld(0xd300);E(0x4a,0x4a,0x4a,0x4a);E(0x60)
    L('prev_tone');E(0,26,31,30)
    L('next_tone');E(0,30,26,31)
    L('quad');E(*(v&255 for v in QUAD))
    L('stick_past');E(15)
    for name in ('mouse_enabled','mouse_past','mouse_now','mouse_pair','mouse_x','mouse_y'):L(name);E(0)
