"""Run the real SD player against the single-preset receiver contract."""
from test_gaia_song import program,root,song
from pathlib import Path
import subprocess
import tempfile

source=program.split('static int piano,')[0]+r"""
static unsigned hits,offs,pc,slot,panic,mod,bend;
static bool otg_send(unsigned cin,unsigned s,unsigned a,unsigned b,bool verbose){
    assert(cin==s>>4 && !(s&15)); // also rejects USB SysEx fragments
    if(s==144){hits++;assert(a!=36);}
    else if(s==128)offs++;
    else if(s==192){assert(a==slot);pc++;}
    else if(s==176&&a==120)panic++;
    else if(s==176&&a==1)mod++;
    else if(s==224)bend++;
    else assert(0);
    return true;
}
#include "sd_player.c"
int main(void){
    FILE *f=fopen("TEST.MID","rb");assert(f);
    size=fread(storage.song,1,sizeof storage.song,f);fclose(f);
    for(slot=0;slot<12;slot++){
        hits=offs=pc=panic=mod=bend=0;
        set(MP_LOADED);meta_reset(&metadata,8000000);
        assert(mp_start_multi(true,256+slot)&&mp_play()&&mp_state()==MP_DONE);
        assert(hits==6&&offs==6&&pc==1&&panic==2&&mod==2&&bend==2);
    }
    hits=offs=0;
    assert(saa_event(144,60,90)&&saa_event(145,60,84)&&hits==1);
    assert(saa_event(176,123,0)&&offs==0);
    assert(saa_event(145,60,0)&&offs==1);
    assert(saa_event(0xe1,0,72)&&bend==2);
    assert(saa_event(0xb1,1,77)&&mod==2);
    set(MP_LOADED);slot=0;hits=offs=0;
    assert(!mp_start_multi(true,268));
    assert(mp_start_multi(true,256+5*16)&&mp_play()&&hits==4&&offs==4);
    assert(saa_event(0xe4,0,72)&&bend==5);
    assert(saa_event(0xb4,1,77)&&mod==5);
    puts("PASS MIDI2SAA slots 1-12, channel 1 only, shared notes, solo, panic, no drums or SysEx");
}
"""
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
