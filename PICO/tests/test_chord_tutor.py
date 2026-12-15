"""Run the shared 6502 tutor against the existing mocked SIO/CIO harness."""
import test_song_tutor as harness
from build_chord_tutor import build,demo_files,CHORDS,GROUPS,CHORD_PHRASES,CHORD_STARTS
from build_song_tutor import keyboard_bitmap,BITMAP,HEIGHT,STRIDE,CH
from check_midi import check
def picture(notes=()):
    normal=keyboard_bitmap();result=bytearray(normal)
    for n in notes:
        for i,v in enumerate(keyboard_bitmap(n)):result[i]^=normal[i]^v
    return bytes(result)
def test():
    assert len(demo_files())==13
    for name,data in demo_files().items():assert check(data)[0]==0,name
    assert all(48<=n<=59 for _,ns,_ in CHORDS for n in ns)
    harness.build=build;harness.demo_files=demo_files
    c=harness.Machine();c.run("main")
    def graphic(cid=None):
        assert bytes(c.m[BITMAP:BITMAP+HEIGHT*STRIDE])==picture(CHORDS[cid][1] if cid is not None else ())
    def on(n):return (9,0x90,n,90)
    def off(n):return (8,0x80,n,0)
    def chord(cid):
        ns=CHORDS[cid][1];c.notes(*(on(n) for n in ns));assert c.get("good")==1
        c.notes(*(off(n) for n in ns))
    assert "C MAJOR" in c.line(3) and "C3 E3 G3" in c.line(5);graphic(0)
    c.tap(60);assert "WRONG: C4" in c.line(18)
    c.notes(on(48));assert c.get("matched")==1 and c.get("good")==0
    c.notes(on(52));assert c.get("matched")==2 and c.get("good")==0
    c.notes(off(48),off(52));assert c.get("phrase")==0
    c.notes(on(55),on(48),on(52));assert c.get("good")==1 and "RELEASE ALL" in c.line(18)
    c.notes(on(49));assert not c.get("good") and "WRONG: C#3" in c.line(18)
    c.notes(off(49));assert c.get("good")==1
    c.notes(off(48),off(55));assert c.get("phrase")==0
    c.notes(off(52));assert c.get("phrase")==1;graphic(3)
    chord(3);assert c.get("phrase")==2;graphic(4)
    chord(4);assert "LESSON COMPLETE" in c.line(18);graphic()
    c.key(30);assert c.get("phrase")==CHORD_STARTS[1];graphic(1)
    c.key(63);chord(1);assert "CHORD COMPLETE" in c.line(18);graphic()
    c.key(63);assert c.get("phrase")==4;graphic(2)
    c.key(0);assert c.opened[-1]=="CHDB02.MID"
    c.tick();assert c.get("demo")==3;graphic(2)
    c.state=2;c.tick();c.tick();assert "YOUR TURN" in c.line(18);graphic(2)
    c.key(26);assert c.get("phrase")==CHORD_STARTS[2];graphic(0)
    c.key(58);assert c.opened[-1]=="CHDC00.MID"
    c.tick();graphic(0);c.elapsed=2100;c.tick();graphic(4)
    c.key(33);assert c.get("demo")==0;graphic(0)
    c.dropped=1;c.tick();assert "T TO RESET" in c.line(18)
    c.key(45);assert not c.get("lost")
    # All-off must not score as a valid release.
    c.notes(on(48),on(52),on(55));c.notes((11,0xb0,123,0))
    assert c.get("phrase")==CHORD_STARTS[2] and not c.get("good")
    for cid in (0,4,5,3):chord(cid)
    assert "LESSON COMPLETE" in c.line(18);graphic()
    c.m[CH]=28;c.run("exit_return",True);assert c.cio_ops==[12,3,11] and c.ops[-1]==(0x52,2,0)
    print("PASS exact triads, staggered presses, extras and recovery, partial release, auto/manual, demo cue, loss, all-off, final stop, clean exit")
if __name__=="__main__":test()
