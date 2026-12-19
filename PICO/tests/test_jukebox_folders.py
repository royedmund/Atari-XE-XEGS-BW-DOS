"""Exercise the real FatFs browse layer with a deterministic fake SD tree."""
from pathlib import Path
import subprocess
import tempfile, sys

ROOT = Path(__file__).resolve().parents[1]
PROGRAM = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define FF_USE_LFN 1
typedef unsigned FIL,FRESULT,FSIZE_t,UINT;
typedef struct { unsigned kind,index; } DIR;
typedef struct { unsigned fattrib; char fname[256],altname[13]; } FILINFO;
enum {FR_OK,FR_NO_PATH,FR_NO_FILE,FR_DISK_ERR,AM_DIR=1,AM_HID=2,AM_SYS=4};
static char file_path[600];
static const uint8_t tune[]={
    'M','T','h','d',0,0,0,6,0,0,0,1,0,96,
    'M','T','r','k',0,0,0,12,0,144,60,100,0,128,60,0,0,255,47,0};
static unsigned notes;
static unsigned reads, scans;
static bool missing,broken,artist_test;
static FRESULT f_opendir(DIR *d,const char *path){
    scans++;d->index=0;
    if(!strcmp(path,"0:/MIDI/Long Artist Name"))d->kind=8;
    else if(!strcmp(path,"0:/MIDI/A"))d->kind=7;
    else if(!strcmp(path,"0:/MIDI"))d->kind=0;
    else if(!strcmp(path,"0:/MIDI/THECAR~1"))d->kind=1;
    else if(!strcmp(path,"0:/MIDI/THECAR~1/LIVE"))d->kind=2;
    else if(!strcmp(path,"0:/MIDI/EMPTY"))d->kind=3;
    else if(!strcmp(path,"0:/MIDI/MANY"))d->kind=4;
    else if(!strcmp(path,"0:/MIDI/SCANMAX"))d->kind=5;
    else if(!strncmp(path,"0:/MIDI/DEEP",12))d->kind=6;
    else return FR_NO_PATH;
    if(missing&&d->kind==1)return FR_NO_PATH;
    return FR_OK;
}
static void row(FILINFO *i,const char *name,const char *alias,unsigned attr){
    strcpy(i->fname,name);strcpy(i->altname,alias);i->fattrib=attr;
}
static FRESULT f_readdir(DIR *d,FILINFO *i){
    unsigned n=d->index++;reads++;
    memset(i,0,sizeof *i);
    if(broken&&d->kind==1)return FR_DISK_ERR;
    if(d->kind==8){if(!n)row(i,"another song.mid","",0);return FR_OK;}
    if(d->kind==7){if(!n)row(i,"midifile.mid","MIDIFILE.MID",0);return FR_OK;}
    if(artist_test&&d->kind==0){
        if(!n)row(i,"A","",AM_DIR);
        if(n==1)row(i,"The Cars","THECAR~1",AM_DIR);
        if(n==2)row(i,"Long Artist Name","",AM_DIR);
        return FR_OK;
    }
    if(d->kind==0){
        switch(n){
        case 0: row(i,".", "",AM_DIR);break;
        case 1: row(i,"..","",AM_DIR);break;
        case 2: row(i,"Same.mid","SAME.MID",0);break;
        case 3: row(i,"The Cars","THECAR~1",AM_DIR);break;
        case 4: row(i,"Empty","EMPTY",AM_DIR);break;
        case 5: row(i,"Many","MANY",AM_DIR);break;
        case 6: row(i,"Scan Limit","SCANMAX",AM_DIR);break;
        case 7: row(i,"Deep","DEEP",AM_DIR);break;
        case 8: row(i,"Hidden Folder","HIDDEN",AM_DIR|AM_HID);break;
        case 9: row(i,"System.MID","SYSTEM.MID",AM_SYS);break;
        case 10: row(i,"Notes.txt","NOTES.TXT",0);break;
        case 11: row(i,"Bad","../BAD",AM_DIR);break;
        }
    }else if(d->kind==1){
        if(n==0)row(i,"Same.mid","SAME.MID",0);
        if(n==3)row(i,"a song.mid","ASONG~1.MID",0);
        if(n==1)row(i,"Live","LIVE",AM_DIR);
        if(n==2)row(i,"A very long track name with suffix.midi","AVERYL~1.MID",0);
    }else if(d->kind==2){
        if(!n)row(i,"Same.mid","SAME.MID",0);
    }else if(d->kind==4){
        char name[13];
        if(n<65){snprintf(name,sizeof name,"S%03u.MID",n);row(i,name,"",0);}
        else if(n<130){snprintf(name,sizeof name,"D%03u",n-65);row(i,name,"",AM_DIR);}
    }else if(d->kind==5){
        if(n<1025)row(i,"IGNORE.TXT","",0);
    }else if(d->kind==6){
        if(!n)row(i,"Deep","DEEP",AM_DIR);
    }
    return FR_OK;
}
static FRESULT f_closedir(DIR *d){(void)d;return FR_OK;}
static FRESULT f_open(FIL *f,const char *path,unsigned mode){
    (void)f;(void)mode;strcpy(file_path,path);
    return strstr(path,"ASONG~1.MID")||strstr(path,"MIDIFILE.MID")||strstr(path,"another song.mid")?FR_OK:FR_NO_FILE;
}
#define FA_READ 1
#define f_lseek(...) FR_OK
#define f_read(f,p,n,g) (memcpy(p,tune,n),*(g)=(n),FR_OK)
#define f_size(...) sizeof tune
#define f_close(...) FR_OK
#define HCD_SPEED_FULL 1
#define hcd_port_speed() HCD_SPEED_FULL
static uint64_t time_us_64(void){return 0;}
static void sleep_us(unsigned us){(void)us;}
static bool otg_send(unsigned c,unsigned s,unsigned a,unsigned b,bool v){
    (void)c;(void)v;
    if(s==144&&a==60&&b==100)notes++;
    return true;
}
#include "sd_player.c"
static uint8_t r[40];
static void op(unsigned action,unsigned index,unsigned err,unsigned count){
    mp_browser_reply(action,index,r);
    assert(!memcmp(r,"DIR!",4)&&r[4]==err&&r[5]==count);
}
static void selected(unsigned n,const char *path){
    assert(mp_browser_select(n));mp_load();
    assert(!strcmp(file_path,path));
    if(mp_state()==MP_LOADED){
        unsigned before=notes;
        assert(mp_start()&&mp_play()&&mp_state()==MP_DONE&&notes==before+1);
    }else assert(mp_state()==MP_ERROR);
}
int main(void){
    char legacy[24];
    mp_directory_refresh();
    mp_directory_reply(0,r);
    assert(!r[4]&&r[5]==1&&r[7]==0);
    assert(mp_directory_path(1,legacy)&&!strcmp(legacy,"0:/MIDI/SAME.MID"));
    assert(mp_select_entry(1));mp_load();assert(!strcmp(file_path,legacy));
    op(1,0,0,1);assert(!memcmp(r+8,"/MIDI",5)&&!r[7]);
    assert(!mp_directory_path(1,legacy)&&!mp_select_entry(1));
    mp_directory_reply(1,r);assert(r[4]==3);
    op(3,0,0,5);op(3,1,0,5);
    assert(!memcmp(r+8,"The Cars",8));
    selected(1,"0:/MIDI/SAME.MID");
    op(4,1,0,3);assert(r[7]==2);
    op(3,0,0,0);op(2,2,0,3);assert(!memcmp(r+27,"...",3));
    selected(1,"0:/MIDI/THECAR~1/SAME.MID");
    selected(2,"0:/MIDI/THECAR~1/AVERYL~1.MID");
    op(2,3,0,3);assert(!memcmp(r+8,"a song.mid",10));selected(3,"0:/MIDI/THECAR~1/ASONG~1.MID");
    op(4,1,4,3);
    op(5,0,0,1);
    op(4,2,0,0);assert(r[7]==2);
    op(3,0,0,0);assert(!mp_browser_select(1));
    op(5,0,0,1);
    op(4,3,0,64);assert(r[7]==3);
    op(3,0,0,0);assert(r[7]==2);
    op(2,64,0,64);assert(!memcmp(r+8,"S063",4));
    op(5,0,0,1);
    unsigned before=reads;op(4,4,0,0);
    assert(reads-before==1024&&r[7]==3);
    op(3,0,0,0);assert(r[7]==3);op(5,0,0,1);
    missing=true;op(4,1,1,1);missing=false;
    selected(1,"0:/MIDI/SAME.MID");
    broken=true;op(4,1,2,1);broken=false;
    selected(1,"0:/MIDI/SAME.MID");
    op(4,5,0,0);

    before=scans;op(4,1,4,0);assert(scans==before);
    assert(inside);
    set(MP_PLAYING);before=scans;op(5,0,5,0);assert(scans==before);
    assert(!mp_browser_select(1));set(MP_STOPPED);
    op(1,0,0,1);assert(!inside);
    mp_directory_refresh();assert(mp_directory_path(1,legacy));
    assert(!mp_browser_select(1));assert(mp_select_entry(1));mp_load();
    artist_test=true;op(1,0,0,0);assert(r[7]==4);op(3,0,0,3);
    op(4,1,0,1);selected(1,"0:/MIDI/A/MIDIFILE.MID");
    op(5,0,0,0);op(4,3,0,1);selected(1,"0:/MIDI/Long Artist Name/another song.mid");
    assert(notes==3);
    puts("PASS folder snapshots, bounded scans, depth, LFN aliases, duplicate names, safe rollback, legacy isolation");
}
"""

if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / 'pico').mkdir()
        for name in ('pico/stdlib.h', 'otg_midi.h', 'usb_hcd.h', 'ff.h'):
            (work / name).touch()
        (work / 'test.c').write_text(PROGRAM)
        fw = ROOT/'firmware'
        subprocess.run(['cc','-std=c11','-fsanitize=undefined','-I.','-I',str(fw),
                        'test.c',str(fw/'smf_player.c'),'-o','folders'],cwd=work,check=True)
        subprocess.run([str(work/'folders')],cwd=work,check=True)
