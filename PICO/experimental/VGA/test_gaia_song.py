"""Build a small listening test and send it through the production SD player."""
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'tests'))
from test_multi_player import program

def song(reset=False):
    # Strings precede piano deliberately. The scan must save Yamaha for piano.
    track=bytearray()
    if reset:  # Only in simulation. The player must swallow the GM reset.
        track.extend(bytes.fromhex("00 F0 05 7E 7F 09 01 F7"))
    for channel,patch,keys in [(2,48,[60,64]),(4,0,[60,64,67,72]),
                               (9,None,[36,38,42,46,45,50,39,51,56,64])]:
        if patch is not None:track.extend([0,192+channel,patch])
        for key in keys:
            track.extend([0,144+channel,key,92,96,128+channel,key,0])
    track.extend([0,255,47,0])
    return struct.pack('>4sIHHH4sI',b'MThd',6,0,1,96,b'MTrk',len(track))+track

# Reuse the same fake FatFs, USB speed and clock as the baseline regression.
source=program.split('static int piano,')[0]+r"""
static unsigned hits[16],offs[16];
static bool otg_send(unsigned cin,unsigned s,unsigned a,unsigned b,bool verbose){
    // Any forwarded SysEx would arrive here with a system CIN.
    assert(cin==s>>4 && cin>=8 && cin<=14);
    if(cin==9&&b)hits[s&15]++;
    if(cin==8)offs[s&15]++;
    if(s==192)assert(a==0);
    return true;
}
#include "sd_player.c"
int main(void){
    FILE *f=fopen("TEST.MID","rb");assert(f);
    size=fread(storage.song,1,sizeof storage.song,f);fclose(f);
    route_launch_default();route_scan_reset();
    assert(!smf_run_ex(storage.song,size,NULL,route_scan,NULL,NULL));
    for(int mute=0;mute<=1;mute++){
        memset(hits,0,sizeof hits);memset(offs,0,sizeof offs);
        set(MP_LOADED);meta_reset(&metadata,8000000);
        assert(mp_start_multi(mute,6)&&mp_play()&&mp_state()==MP_DONE);
        for(unsigned i=0;i<16;i++){
            unsigned expected=i==0?4:i==2?2:mute?0:i==9?2:i==15?8:0;
            assert(hits[i]==expected&&offs[i]==expected);
        }
    }
    puts("PASS GAIA SD playback, matching note offs, drum mute and song SysEx filtering");
}
"""
if __name__=='__main__':
    if len(sys.argv)==2:Path(sys.argv[1]).write_bytes(song())
    with tempfile.TemporaryDirectory() as td:
        work=Path(td)
        (work/'pico').mkdir()
        for name in ('pico/stdlib.h','otg_midi.h','usb_hcd.h','ff.h'):(work/name).touch()
        (work/'test.c').write_text(source)
        (work/'TEST.MID').write_bytes(song(True))
        fw=root/'firmware'
        subprocess.run(['cc','-std=c11','-fsanitize=undefined','-I.','-I',str(fw),
            'test.c',str(fw/'smf_player.c'),'-o','test'],cwd=work,check=True)
        subprocess.run([str(work/'test')],cwd=work,check=True)
