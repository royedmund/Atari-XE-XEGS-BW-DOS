"""PICO Bus 1.1. Generate only the requested Atari OS SIO routines."""
from typing import NamedTuple


class Wire(NamedTuple):
    command: int
    length: int
    magic: bytes
    timeout: int = 2
    direction: int = 0x40


WIRES = {
    'sd_status': Wire(0x60,8,b'XFER\x01\x80',5),
    'sd_open_read': Wire(0x61,13,b'',5,0x80),
    'sd_read': Wire(0x62,130,b'',5),
    'sd_create': Wire(0x63,13,b'',5,0x80),
    'sd_write': Wire(0x64,130,b'',5,0x80),
    'sd_finish': Wire(0x65,8,b'XFER\x01\x80',5),
    'sd_list': Wire(0x67,18,b'',5),
    'vu16': Wire(0x56,24,b'VU16',4),
    'fw_check': Wire(0x46,16,b'FWUP\x01',5),
    'fw_write': Wire(0x47,16,b'FWUP\x01',5),
    'fw_status': Wire(0x48,16,b'FWUP\x01',5),
    'fw_restart': Wire(0x4a,16,b'FWUP\x01',5),
    'mus_control': Wire(0x76,16,b'MUS1\x01',2),
    'mus_load': Wire(0x77,128,b'',2,0x80),
    'gfx_control': Wire(0x74,12,b'GFX1\x01',2),
    'gfx_draw': Wire(0x75,84,b'',2,0x80),
    'realtime': Wire(0x73,40,b'RT1!',1),
    'wifi': Wire(0x71,48,b'WF1',6),
    'id': Wire(0x49,8,b'MIDI'),
    'usb': Wire(0x55,8,b'USB!'),
    'scale': Wire(0x43,8,b'SCAL'),
    'sync': Wire(0x68,8,b'SYN!\x01'),
    'midi': Wire(0x52,64,b'RXM!\x01'),
    'seq': Wire(0x59,16,b'AXS!\x02'),
    'file': Wire(0x5a,40,b'AXF!',32),
    'gaia': Wire(0x6c,76,b'GSH!\x01'),
    'directory': Wire(0x44,40,b'DIR!',4),
    'select': Wire(0x4e,8,b'PLAY',4),
    'play': Wire(0x50,8,b'PLAY',4),
    'stop': Wire(0x58,8,b'PLAY',4),
    'status': Wire(0x51,8,b'PLAY',4),
    'metadata': Wire(0x4d,40,b'META'),
    'peaks': Wire(0x56,56,b'TRK!',4),
}

# Service, AUX1 (None means caller's A), AUX2.
CALLS = {
    'vga_saa':('metadata',94,250),
    'saa_select':('metadata',None,248),
    'saa_play':('play',94,0),
    'vga_gaia':('metadata',93,250),  # VGAGAIA opens and requests the shared DIN setup
    'rt_discover':('realtime',0,0),
    'identify':('id',0,0), 'usb_status':('usb',0,0), 'usb_scale':('scale',0,0),
    'midi_directory':('directory',None,0), 'midi_select':('select',None,0),
    'midi_play':('play',0,0), 'midi_play_no_drums':('play',10,0), 'midi_stop':('stop',0,0),
    'midi_status':('status',0,0), 'midi_peaks':('peaks',0,0),
}
for prefix,service,high,names in (
    ('sync','sync',0x53,'status arm cancel release'),
    ('midi','midi',0,'input poll release piano axiom'),
    ('gaia','gaia',0,'poll identify common tone1 tone2 tone3 capture cached_common cached_tone1 cached_tone2 cached_tone3 repair'),
):
    for op,name in enumerate(names.split()):
        CALLS[prefix+'_'+name]=(service,op,high)
for op,name in ((0,'status'),(1,'stop'),(2,'play'),(3,'loop'),(6,'record')):
    CALLS['seq_'+name]=('seq',op,1)
CALLS.update(profile_discover=('gaia',15,0),profile_poll=('gaia',0,0),
             profile_current=('gaia',16,0),profile_select=('gaia',16,None),
             profile_clear=('gaia',16,127))
CALLS['gaia_version']=('gaia',14,0)


def emit(a, label, service, dst, low=None, high=0, state=None, transport=None):
    """Emit one callable routine. None low uses A. None high uses X.
    String high reads a RAM byte. state receives validated GSH state or $FF.
    A=1 valid envelope, A=0 failure. DSTATS retains OS status.
    """
    wire=WIRES[service]
    if not 0x400 <= dst <= 0x10000-wire.length:
        raise ValueError('reply buffer outside working memory')
    if state is not None and service!='gaia':
        raise ValueError('state requires GSH')
    if label in a.labels:
        raise ValueError(label)
    L,E,I,A,R=a.label,a.e,a.i,a.a,a.r
    def put(p,v):
        if not isinstance(v,int) or not 0<=v<=255:raise ValueError(v)
        I(0xa9,v)
        A(0x8d,p)
    bad=label+'_invalid'
    L(label)
    # Save caller arguments in DAUX1/2 before using A to build the rest
    # of the device control block. A fixed field is emitted as LDA #n, STA.
    if low is None:A(0x8d,0x30a)
    else:put(0x30a,low)
    if high is None:A(0x8e,0x30b)
    elif isinstance(high,str):
        A(0xad,high)
        A(0x8d,0x30b)
    else:put(0x30b,high)
    if state is not None:put(state,255)
    # Reject bad directory indices before SIO. No truncation to a different slot.
    if service in ('directory','select'):
        A(0xad,0x30a)
        if service=='select':R(0xf0,label+'_range')
        I(0xc9,65)
        R(0x90,label+'_ok')
        L(label+'_range')
        put(0x303,0)
        I(0xa9,0)
        E(0x60)
        L(label+'_ok')
    if transport and wire.direction!=0x40:raise ValueError("shared transport is read-only")
    if transport:
        put(0x302,wire.command)
        put(0x308,wire.length)
        A(0x20,transport)
    else:
        # Fill $0300..$0309 in OS order. Device, unit, command, direction,
        # buffer pointer, timeout, spare and length. Both words are little endian.
        for off,v in enumerate((0x6d,1,wire.command,wire.direction,dst&255,dst>>8,
                                wire.timeout,0,wire.length,0)):
            put(0x300+off,v)
        A(0x20,0xe459)
        E(0xd8)
    def check(off,limit,branch=0xd0):
        A(0xad,off)
        I(0xc9,limit)
        R(branch,bad)
    # SIOV replaces direction with its result. Check it before inspecting
    # the buffer, which can still contain the previous successful reply.
    # BNE rejects a mismatched byte. BCS rejects values at or above a limit.
    check(0x303,1)
    for i,v in enumerate(wire.magic):check(dst+i,v)
    if service=='sd_read':
        check(dst,129,0xb0)
        check(dst+1,0)
    elif service=='sd_list':check(dst,3,0xb0)
    elif service=='midi':
        check(dst+6,7,0xb0)
        check(dst+7,129,0xb0)
    elif service=='realtime':
        check(dst+4,7,0xb0)
        check(dst+7,5,0xb0)
        check(dst+34,21,0xb0)
        if low is not None:check(dst+38,low)
    elif service=='seq':
        A(0xad,dst+5)
        I(0x29,127)
        I(0xc9,6)
        R(0xb0,bad)
    elif service in ('usb','scale'):check(dst+4,5,0xb0)
    elif service=='directory':check(dst+5,65,0xb0)
    elif service in ('play','select','stop','status','peaks'):
        check(dst+4,7,0xb0)
        check(dst+7,5,0xb0)
    elif service=='gaia':
        check(dst+8,63,0xb0)
        check(dst+5,5,0xb0)
        if state is not None:A(0x8d,state)
    I(0xa9,1)
    E(0x60)
    L(bad)
    I(0xa9,0)
    E(0x60)


def bind(a, dst, capacity, *names):
    """Emit named JSR targets with a shared caller-owned reply buffer."""
    groups={}
    if len(set(names))!=len(names):raise ValueError('duplicate binding')
    for name in names:
        service,low,high=CALLS[name]
        if WIRES[service].length>capacity:raise ValueError('short buffer for '+name)
        groups.setdefault((service,high),[]).append((name,low))
    # Share constant DCB fields when several services use the same timeout.
    transports={}
    for timeout in sorted({WIRES[s].timeout for s,h in groups}):
        if sum(WIRES[s].timeout==timeout for s,h in groups)<2:continue
        target='pico_io_'+names[0]+'_'+str(timeout)
        transports[timeout]=target
        a.label(target)
        for off,v in ((0,0x6d),(1,1),(3,0x40),(4,dst&255),(5,dst>>8),(6,timeout),(7,0),(9,0)):
            a.i(0xa9,v)
            a.a(0x8d,0x300+off)
        a.a(0x20,0xe459)
        a.e(0xd8,0x60)
    for (service,high),entries in groups.items():
        transport=transports.get(WIRES[service].timeout)
        if len(entries)==1:
            name,low=entries[0]
            emit(a,'pico_'+name,service,dst,low,high,transport=transport)
            continue
        target='pico_wire_'+entries[0][0]
        for name,low in entries:
            a.label('pico_'+name)
            if low is not None:a.i(0xa9,low)
            a.a(0x4c,target)
        emit(a,target,service,dst,high=high,transport=transport)


def capture_job(a, dst, capacity=76):
    """One GAIA job per application. Call start, then step once per main loop.
    step performs at most one OS exchange. State 0 idle, 1 running, 2 done,
    3 transport/protocol failure, 4 poll budget exhausted, 5 device error.
    """
    if capacity<76:raise ValueError('capture requires 76 bytes')
    L,E,I,A,R=a.label,a.e,a.i,a.a,a.r
    def put(p,v):
        I(0xa9,v)
        A(0x8d,p)
    def jump(p):A(0x4c,p)
    def require(p,v):
        A(0xad,p)
        I(0xc9,v)
        E(0xf0,3)
        jump('job_bad')
    L('job_start')
    A(0xad,'job_state')
    I(0xc9,1)
    R(0xf0,'job_return')
    put('job_state',1)
    put('job_op',1)
    put('job_send',1)
    put('job_count',0)
    L('job_return')
    A(0xad,'job_state')
    E(0x60)
    L('job_step')
    A(0xad,'job_state')
    I(0xc9,1)
    R(0xd0,'job_return')
    A(0xad,'job_send')
    R(0xf0,'job_wait')
    put('job_send',0)
    put('job_budget',120)
    A(0xad,'job_op')
    jump('job_transfer')
    L('job_wait')
    A(0xad,0x14)
    E(0x38)
    A(0xed,'job_tick')
    I(0xc9,6)
    R(0x90,'job_return')
    A(0xce,'job_budget')
    R(0xd0,'job_poll')
    put('job_state',4)
    jump('job_return')
    L('job_poll')
    I(0xa9,0)
    L('job_transfer')
    A(0x20,'job_query')
    I(0xc9,1)
    R(0xd0,'job_bad')
    A(0xad,0x14)
    A(0x8d,'job_tick')
    A(0xad,dst+7)
    A(0xcd,'job_op')
    R(0xd0,'job_bad')
    A(0xad,dst+5)
    I(0xc9,1)
    R(0xf0,'job_return')
    I(0xc9,2)
    R(0xf0,'job_return')
    I(0xc9,4)
    R(0xf0,'job_error')
    I(0xc9,3)
    R(0xf0,'job_done')
    L('job_bad')
    put('job_state',3)
    jump('job_return')
    L('job_error')
    # Only a timeout on the initial full dump permits one targeted RQ1 repair.
    A(0xad,'job_op')
    I(0xc9,6)
    R(0xd0,'job_failed')
    require(dst+8,56)
    A(0xad,dst+13)
    I(0xc9,1)
    R(0xd0,'job_failed')
    A(0xad,dst+10)
    I(0xc9,26)
    R(0xb0,'job_bad')
    A(0x8d,'job_count')
    put('job_op',11)
    jump('job_next')
    L('job_failed')
    put('job_state',5)
    jump('job_return')
    L('job_done')
    A(0xad,'job_op')
    I(0xc9,1)
    R(0xd0,'job_summary')
    require(dst+8,0)
    put('job_op',6)
    L('job_next')
    put('job_send',1)
    jump('job_return')
    L('job_summary')
    for off,v in ((8,56),(10,25),(13,0),(14,0x93),(15,6)):require(dst+off,v)
    put('job_count',25)
    put('job_state',2)
    jump('job_return')
    for field in ('state','op','send','tick','budget','count'):
        L('job_'+field)
        E(0)
    emit(a,'job_query','gaia',dst)

def player_realtime(a, dst, rt):
    """Optional RT1 acceleration. Legacy TRK!/META callers keep their layout.
    Only negotiate once, only poll the active player, and never retry a
    destructive RT read after a bad SIO reply. Subsequent reads use legacy.
    The two reply buffers must not overlap.
    """
    assert dst+80<=rt or rt+40<=dst
    L,E,I,A,R=a.label,a.e,a.i,a.a,a.r
    emit(a,'rt_discover','realtime',rt,low=0)
    emit(a,'rt_player','realtime',rt,low=1)
    L('rt_probe')
    A(0x20,'rt_discover');R(0xf0,'rt_no')
    A(0xad,rt+36);I(0x29,1);A(0x8d,'rt_enabled')
    E(0x60)
    L('rt_no');I(0xa9,0);A(0x8d,'rt_enabled');E(0x60)
    L('player_poll')
    A(0xad,'rt_enabled');E(0xd0,3);A(0x4c,'rt_legacy')
    A(0x20,'rt_player');E(0xd0,3);A(0x4c,'rt_fail')
    for n in range(4,8):A(0xad,rt+n);A(0x8d,dst+n)
    for n in range(16):A(0xad,rt+8+n);A(0x8d,dst+9+3*n)
    I(0xa9,1);E(0x60)
    L('rt_fail');I(0xa9,0);A(0x8d,'rt_enabled')
    L('rt_legacy');A(0x4c,'pico_midi_peaks')
    L('player_time')
    A(0xad,'rt_enabled');R(0xf0,'rt_meta')
    for n in range(11):A(0xad,rt+24+n);A(0x8d,dst+4+n)
    I(0xa9,1);E(0x60)
    L('rt_meta');A(0x4c,'meta')
    L('rt_enabled');E(0)
