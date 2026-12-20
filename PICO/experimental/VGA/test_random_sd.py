"""Exercise the real stopped-only random tree scanner on the fake FatFs."""
from pathlib import Path
import sys, tempfile, subprocess
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'tests'))
from test_jukebox_folders import PROGRAM
s=PROGRAM[:PROGRAM.index('int main(void){')]
# Test-only switches for empty and exactly one track (all other entries absent).
s=s.replace('static bool missing,broken,artist_test;','static bool missing,broken,artist_test,empty_tree,one_song;')
s=s.replace('    if(broken&&d->kind==1)', '''    if(empty_tree)return FR_OK;
    if(one_song){if(d->kind==0&&!n)row(i,"Single.MID","",0);return FR_OK;}
    if(broken&&d->kind==1)''')
s+=r'''
static unsigned selection(void){
    mp_random_reply(0,r);assert(r[4]==6);
    unsigned polls=0;
    do {mp_random_reply(1,r);assert(++polls<300);}while(r[4]==6);
    assert(!r[4]&&r[6]>0&&r[6]<=r[5]&&!depth&&!walk_active);
    return r[6];
}
int main(void){setbuf(stdout,NULL);
    unsigned counts[4]={0},past_limit=0;
    char previous[PATH_BYTES]="";
    root_scan(true);
    for(unsigned i=0;i<7000;i++){
        unsigned n=selection();
        assert(mp_browser_select(n));assert(strcmp(previous,selected_path));
        strcpy(previous,selected_path);
        if(!strcmp(current,MIDI_ROOT))counts[0]++;
        else if(!strcmp(current,MIDI_ROOT "/THECAR~1"))counts[1]++;
        else if(!strcmp(current,MIDI_ROOT "/THECAR~1/LIVE"))counts[2]++;
        else if(!strcmp(current,MIDI_ROOT "/MANY")){
            counts[3]++;
            if(strstr(selected_path,"S064.MID"))past_limit++;
        }else assert(0);
        set(MP_DONE);
    }
    for(unsigned i=0;i<4;i++){printf("folder %u selected %u times\n",i,counts[i]);}
    // 70 songs across four folders containing 1, 3, 1 and 65 songs.
    unsigned expected[]={100,300,100,6500};
    for(unsigned i=0;i<4;i++){
        assert(counts[i]>expected[i]*3/4 && counts[i]<expected[i]*5/4);}
    assert(past_limit>0); // chosen even outside first 64 snapshot entries
    for(unsigned batch=0;batch<30;batch++){
        mp_random_reply(3,r);assert(r[4]==6);
        while(r[4]==6)mp_random_reply(1,r);
        assert(!r[4]&&queued&&r[5]==14&&r[6]==1&&strcmp(queue_paths[0],selected_path));
        for(unsigned i=0;i<14;i++){
            mp_browser_reply(2,i+1,r);
            assert(!r[4]&&r[5]==14&&r[8]);
            for(unsigned k=0;k<i;k++)assert(strcmp(queue_paths[i],queue_paths[k]));
            assert(mp_browser_select(i+1)&&!strcmp(selected_path,queue_paths[i]));
            set(MP_DONE);
        }
        strcpy(previous,queue_paths[3]);
        mp_random_reply(3,r);mp_random_reply(1,r);mp_stop();
        assert(mp_browser_select(4)&&!strcmp(previous,selected_path));set(MP_DONE);
    }
    mp_browser_reply(1,0,r);assert(!queued);
    one_song=true;
    unsigned n=selection();assert(mp_browser_select(n));assert(!strcmp(selected_path,MIDI_ROOT "/Single.MID"));
    set(MP_DONE);n=selection();assert(mp_browser_select(n));assert(!strcmp(selected_path,MIDI_ROOT "/Single.MID"));
    set(MP_DONE);one_song=false;empty_tree=true;
    mp_random_reply(0,r);assert(r[4]==6);mp_random_reply(1,r);assert(r[4]==7&&!depth);
    empty_tree=false;
    mp_random_reply(0,r);mp_random_reply(1,r);assert(depth&&walk_active);mp_stop();assert(!depth&&!walk_active);
    set(MP_PLAYING);mp_random_reply(0,r);assert(r[4]==5&&!depth);set(MP_DONE);
    broken=true;mp_random_reply(0,r);while(r[4]==6)mp_random_reply(1,r);
    assert(r[4]==2&&!depth);broken=false;
    artist_test=true;n=selection();assert(mp_browser_select(n));assert(strstr(selected_path,".mid")||strstr(selected_path,".MID"));
    puts("PASS recursive real FatFs reservoir, no immediate repeat, >64 files, one/zero tracks, cancellation, read errors, playback gate");
}
'''
with tempfile.TemporaryDirectory() as tmp:
    work=Path(tmp);(work/'pico').mkdir()
    for name in ('pico/stdlib.h','otg_midi.h','usb_hcd.h','ff.h'):(work/name).touch()
    (work/'test.c').write_text(s)
    fw=root/'firmware'
    subprocess.run(['cc','-std=c11','-fsanitize=undefined','-I.','-I',str(fw),'test.c',str(fw/'smf_player.c'),'-o','random'],cwd=work,check=True)
    subprocess.run([str(work/'random')],cwd=work,check=True)
