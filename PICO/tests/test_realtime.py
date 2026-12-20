"""RT1 integration with native player clients, including an old firmware NAK."""
from test_jukebox import Machine as Jukebox, play as play_jukebox, row
from test_multi import Machine as Multi, play as play_multi

for machine,play in ((Jukebox,play_jukebox),(Multi,play_multi)):
    for enabled in (True,False):
        x=machine(2)
        x.rt=enabled
        x.run('main')
        assert x.get('rt_enabled')==enabled
        assert x.ops.count(('s',0))==1
        play(x)
        x.ops.clear()
        x.timing=b'01:0203:04'+bytes([7])
        x.advance(20)
        x.vel=127;x.peaks={9:110}
        x.tick()
        assert x.get('fill')==7
        assert x.m[x.labels['level']]==12
        assert x.m[x.labels['level']+9]>=10
        assert '01:02 / 03:04' in row(x,12)
        assert ('s',1) in x.ops if enabled else ('V',0) in x.ops and ('M',1) in x.ops
        if enabled:
            assert ('V',0) not in x.ops and ('M',1) not in x.ops
            # A failed snapshot disables the extension without interrupting playback.
            x.rt=False
            x.tick()
            assert x.get('rt_enabled')==0 and x.state==3
            x.ops.clear();x.tick()
            assert ('s',1) not in x.ops and ('V',0) in x.ops
        x.key(33);assert x.get('phase')==0
print('PASS JUKEBOX/MULTI RT1 discovery, combined poll, clock, peaks, old firmware and failed-extension fallback')
