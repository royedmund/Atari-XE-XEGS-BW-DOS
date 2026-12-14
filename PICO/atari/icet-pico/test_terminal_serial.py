"""Paced real-hardware test: requires ICET031 online, PuTTY closed.
No PC deployment commands; never run against deployment mode.
"""
import argparse, time
def cases():
    return [
        ("DA", b"\x1b[c", b"\x1b[?1;0c"),
        ("DSR", b"\x1b[5n", b"\x1b[0n"),
        ("CPR", b"\x1b[?6l\x1b[4;12H\x1b[6n", b"\x1b[4;12R"),
        ("save/restore", b"\x1b[s\x1b[2;2H\x1b[u\x1b[6n", b"\x1b[4;12R"),
        ("origin", b"\x1b[5;15r\x1b[?6h\x1b[3;7H\x1b[6n", b"\x1b[3;7R"),
        ("origin clamp", b"\x1b[99;99H\x1b[6n", b"\x1b[11;80R"),
        ("bad margins", b"\x1b[15;5r\x1b[1;1H\x1b[6n", b"\x1b[1;1R"),
        ("OSC discard", b"\x1b[?6l\x1b[r\x1b[2;3H\x1b]0;hidden\x07\x1b[6n", b"\x1b[2;3R"),
        ("CAN", b"\x1b[3;3H\x1b[99\x18\x1b[6n", b"\x1b[3;3R"),
        ("oversized CSI", b"\x1b["+b"1;"*20+b"H\x1b[6n", b"\x1b[3;3R"),
    ]
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("port");p.add_argument("--baud",type=int,default=9600)
    p.add_argument("--terminal-online",action="store_true",required=True)
    a=p.parse_args()
    import serial
    with serial.Serial(a.port,a.baud,timeout=.2,write_timeout=2) as s:
        def send(data):
            for b in data:
                s.write(bytes([b]));time.sleep(.03)
        failures=0
        for name,seq,expected in cases():
            s.reset_input_buffer();send(seq)
            reply=b"";deadline=time.monotonic()+5
            while time.monotonic()<deadline and len(reply)<len(expected):
                reply+=s.read(128)
            ok=reply==expected
            print(("PASS" if ok else "FAIL"),name,repr(reply), "expected",repr(expected))
            failures+=not ok
        send(b"\x1b[?6l\x1b[r\x1b[0m\x1b[2J\x1b[HABCDEFGH\x1b[1;3H\x1b[2P\x1b[2@XY")
        print("Visual check row 1: ABXYEFGH")
        print("Failures:",failures,"(visual result not automatically checked)")
        return int(bool(failures))
if __name__=="__main__":raise SystemExit(main())
