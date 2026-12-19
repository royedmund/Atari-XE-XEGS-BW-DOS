"""python tests/firmware.py path/to/patched/PICO/firmware"""
from pathlib import Path
import subprocess,sys,tempfile
fw=Path(sys.argv[1]).resolve()
tests=Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as d:
    tmp=Path(d)
    s=(fw/'wifi/wifi.c').read_text()
    (tmp/'reply.inc').write_text(s[s.index('bool wifi_reply('):])
    for name in ('storage','session'):
        exe=tmp/(name+'.exe')
        subprocess.run(['gcc','-std=c11','-I'+str(fw),'-I'+d,str(tests/(name+'.c')),'-o',str(exe)],check=True)
        subprocess.run([str(exe)],check=True)
