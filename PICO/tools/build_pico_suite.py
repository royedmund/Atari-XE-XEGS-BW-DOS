"""Build the shared UI suite using Python 3 and py65."""
from pathlib import Path
import argparse
from build_gaia import ROOT, TOOLS, TESTS, run, validate_xex, APP_COMMANDS

TRANSFER = ROOT/'PICO'/'atari'/'bwtools'/'transfer'
APPS = {
    'mididev':'MIDIDEV', 'picobus':'PICOBUS', 'midimon':'MIDIMON', 'axiom':'AXIOM', 'piano':'PIANO', 'jukebox':'JUKEBOX',
    'piano_tutor':'PIANOTUT', 'song_tutor':'SONGTUT', 'chord_tutor':'CHORDTUT'
}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'build-gaia-xex'/'suite')
    out=parser.parse_args().output.resolve()
    run(TOOLS/'midi_profiles.py','--check')
    run(TESTS/'test_pico_ui.py')
    for name in APPS:
        run(TESTS/('test_pico_bus.py' if name=='picobus' else f'test_{name}.py'))
    run(TRANSFER/'test_transfer.py')
    run(TOOLS/'build_gaia.py','--output',out)
    for name,stem in APPS.items():
        run(TOOLS/f'build_{name}.py',out/(stem+'.XEX'))
    run(TRANSFER/'build_transfer.py',out)
    from build_piano_tutor import demo_midi
    from build_chord_tutor import demo_files
    lessons=out/'TUTOR'
    lessons.mkdir(exist_ok=True)
    for name,data in dict(demo_files(), **{'PTDEMO.MID':demo_midi()}).items():
        (lessons/name).write_bytes(data)
    files=[out/n for _,_,n in APP_COMMANDS]+[out/(n+'.XEX') for n in APPS.values()]
    files.extend(out/(n+'.XEX') for n in ('IMPORT2','EXPORT2','XFERSYNC'))
    for path in files:
        validate_xex(path)
    assert (out/'IMPNEW.XEX').read_bytes()==(out/'IMPORT2.XEX').read_bytes()
    print(f'{len(files)} distinct applications, {sum(p.stat().st_size for p in files)} bytes, plus IMPNEW alias')


if __name__=='__main__':main()
