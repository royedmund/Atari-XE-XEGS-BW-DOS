#!/usr/bin/env python3
"""Build current first-party Atari tools into a fresh local directory."""
import argparse
from pathlib import Path
import subprocess
import sys
import json
import hashlib
from build_gaia import APP_COMMANDS
from build_wifi import APPS as WIFI_APPS, build as wifi_build

ROOT=Path(__file__).resolve().parents[2]
PY=ROOT/"PICO/tools"
AT=ROOT/"PICO/atari"
GENERATORS={
    "WIFISYNC.XEX":PY/"build_wifisync.py",
    "TELNET80.XEX":PY/"build_telnet80.py",
    "TIMESYNC.XEX":PY/"build_timesync.py",
    "DARK.XEX":PY/"build_dark.py",
    "PICOUPD.XEX":PY/"build_picoupd.py",
    "MIDIDEV.XEX":PY/"build_mididev.py",
    "PICOBUS.XEX":PY/"build_picobus.py",
    "JUKEBOX.XEX":PY/"build_jukebox.py",
    "MULTI.XEX":PY/"build_multi.py",
    "PIANOTUT.XEX":PY/"build_piano_tutor.py",
    "SONGTUT.XEX":PY/"build_song_tutor.py",
    "CHORDTUT.XEX":PY/"build_chord_tutor.py",
    "MIDIMON.XEX":PY/"build_midimon.py",
    "PIANO.XEX":PY/"build_piano.py",
    "AXIOM.XEX":PY/"build_axiom.py",
    "AXREC.XEX":PY/"build_axiom_rec.py",
    "AXSTUDIO.XEX":PY/"build_axiom_studio.py",
    "PCSYNC.XEX":PY/"build_pcsync.py",
    "REBOOT.XEX":AT/"bwtools/reboot/build_reboot.py",
    "KALEIDO.XEX":AT/"demos/kaleido/build_kaleido.py",
}
TRANSFER=("IMPORT2.XEX","IMPNEW.XEX","EXPORT2.XEX","XFERSYNC.XEX")
REBUILT=tuple(GENERATORS)+tuple(name for _,_,name in APP_COMMANDS)+TRANSFER+("RMTMIDI.XEX",)

def xex(data):
    if data[:2]!=b"\xff\xff":raise ValueError("Missing Atari XEX header")
    p=2;segments=0;vector=False
    while p<len(data):
        if data[p:p+2]==b"\xff\xff":p+=2;continue
        if p+4>len(data):raise ValueError("Truncated XEX segment header")
        lo=int.from_bytes(data[p:p+2],"little");hi=int.from_bytes(data[p+2:p+4],"little");p+=4
        if hi<lo or p+hi-lo+1>len(data):raise ValueError("Invalid XEX segment")
        vector|=(lo<=0x2e0<=hi or lo<=0x2e2<=hi)
        p+=hi-lo+1;segments+=1
    if not segments or not vector:raise ValueError("Missing XEX entry vector")

def build(out, complete=False):
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False)
    def run(*args):subprocess.run([str(v) for v in args],cwd=ROOT,check=True)
    run(sys.executable,PY/"midi_profiles.py","--check")
    for src,args,name in APP_COMMANDS:run(sys.executable,PY/src,*args,out/name)
    for name,src in GENERATORS.items():run(sys.executable,src,out/name)
    run(sys.executable,AT/"bwtools/transfer/build_transfer.py",out)
    run("node",ROOT/"PICO/rmt-midi/build-rmt-midi.mjs",out/"RMTMIDI.XEX")
    names=REBUILT
    if complete:
        # Image rebuilds keep their historical selection; the downloadable
        # application kit additionally contains every current network client.
        extra=tuple(name+".XEX" for name in WIFI_APPS)
        for name in WIFI_APPS:(out/(name+".XEX")).write_bytes(wifi_build(name))
        names+=extra
        # The transfer builder also generates compatibility COM aliases.
        # Publish one executable per name in this kit, with the XEX extension.
        for name in ("IMPORT2.COM","IMPNEW.COM"):
            (out/name).unlink(missing_ok=True)
    manifest={}
    for name in names:
        data=(out/name).read_bytes();xex(data)
        manifest[name]={"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),
                        "source":"current source build"}
    (out/"TOOLS.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    return manifest

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("output",type=Path)
    p.add_argument("--complete",action="store_true",help="Include all network clients and omit duplicate COM aliases")
    a=p.parse_args();build(a.output,a.complete)
