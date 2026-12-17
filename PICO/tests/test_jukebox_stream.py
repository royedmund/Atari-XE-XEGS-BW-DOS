"""Run the production player with fake FatFs, clock and USB on the host."""
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import sys
fw=Path(__file__).resolve().parents[1]/'firmware'
sys.path.insert(0,str(fw.parent/'tools'))
from check_midi import check
from pc_upload import upload

def song(fmt,div,*tracks):
    return b'MThd'+struct.pack('>IHHH',6,fmt,len(tracks),div)+b''.join(
        b'MTrk'+struct.pack('>I',len(t))+t for t in tracks)

mock=r"""
#include <stdint.h>
#include <stdio.h>
#include <assert.h>
#include <stdbool.h>
#include <stdlib.h>
#define HCD_SPEED_FULL 1
#define FF_USE_LFN 1
#include <string.h>
#define FR_OK 0
#define FR_NO_FILE 1
#define FR_NO_PATH 2
#define AM_DIR 1
#define AM_HID 2
#define AM_SYS 4
#define FA_READ 1
typedef unsigned FSIZE_t,UINT,FRESULT;
typedef int DIR;
typedef struct {char fname[256],altname[13];unsigned fattrib;} FILINFO;
typedef struct {FILE *fp;unsigned size;} FIL;
#define f_size(f) ((f)->size)
#define f_opendir(d,p) (*(d)=0,0)
static int f_readdir(DIR *d,FILINFO *i){
    memset(i,0,sizeof *i);
    switch((*d)++){
    case 0:strcpy(i->fname,"Recovery Playback Demo.mid");strcpy(i->altname,"RECOVE~1.MID");break;
    case 1:strcpy(i->fname,"Recovery Playback Demo Alternate 02.midi");strcpy(i->altname,"RECOVE~2.MID");break;
    case 2:strcpy(i->fname,"FILE.TXT");break;
    }
    return 0;
}
#define f_closedir(d) ((void)(d),0)
static unsigned mode,sent,packets,reads,handles,panic;
static uint64_t now;
static const char *path;
static int f_open(FIL *f,const char *p,int flags){
    assert(!strcmp(p,"0:/MIDI/RECOVE~1.MID"));(void)flags;
    f->fp=fopen(path,"rb");assert(f->fp);handles++;
    fseek(f->fp,0,SEEK_END);f->size=ftell(f->fp);rewind(f->fp);return 0;
}
static int f_lseek(FIL *f,unsigned pos){return fseek(f->fp,pos,SEEK_SET);}
static int f_read(FIL *f,uint8_t *p,unsigned n,unsigned *got){
    reads++;
    if(mode==2&&sent>100)return 1;
    *got=fread(p,1,n,f->fp);return 0;
}
static int f_close(FIL *f){handles--;return fclose(f->fp);}
static int hcd_port_speed(void){return mode==4&&sent>100?0:1;}
static uint64_t time_us_64(void){return now;}
#include "sd_player.h"
static void sleep_us(unsigned n){now+=n;mp_service();}
static bool otg_send(unsigned cin,unsigned s,unsigned a,unsigned b,bool flush){
    (void)a;(void)b;(void)flush;
    if(cin<8)packets++;
    else if((s&240)==176&&a!=11)panic++;
    else {sent++;if(mode==1&&sent==100)mp_stop();}
    mp_service();return true;
}
#include "sd_player.c"
int main(int argc,char **argv){
    assert(argc==8);path=argv[1];mode=atoi(argv[2]);
    mp_directory_refresh();
    uint8_t dir[40];
    mp_directory_reply(2,dir);
    assert(dir[5]==2&&!memcmp(dir+8,"Recovery Playback D...te 02.midi",32));
    char filename[24];
    assert(mp_directory_path(2,filename)&&!strcmp(filename,"0:/MIDI/RECOVE~2.MID"));
    assert(mp_select_entry(1));mp_load();
    if(mode==6)mp_stop();
    while(mp_state()==MP_LOADING)mp_service();
    if(mp_state()==MP_LOADED){assert(mp_start_filtered(mode==5));
#ifdef ATARI_TRACKER
        uint8_t r[56];mp_peak_reply(r);assert(r[5]==128*atoi(argv[7]));
#endif
        mp_play();
#ifdef ATARI_TRACKER
        mp_peak_reply(r);assert(!(r[5]&128));
#endif
    }
    mp_service();
    printf("mode %u state %u sent %u time %llu packets %u reads %u\n",mode,mp_state(),sent,(unsigned long long)now,packets,reads);
    assert(!handles&&mp_state()==(unsigned)atoi(argv[3]));
    if(mode==2)assert(atomic_load(&err)==MP_E_FILE);
    if(mode==4)assert(atomic_load(&err)==MP_E_USB);
    if(!mode||mode==5){
        assert(sent==(unsigned)atoi(argv[4])&&packets==(unsigned)atoi(argv[6]));
        assert(now==strtoull(argv[5],NULL,10));
        if(mp_state()==MP_DONE)assert(panic==48);
    }
}
"""
class Port:
    def write(self,b):self.command=b
    def readline(self):return b'PICO-PC 2\n' if self.command==b'PING\n' else b'OK\n'
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    (d/'pico').mkdir()
    for f in ('pico/stdlib.h','ff.h','usb_hcd.h','otg_midi.h'):(d/f).touch()
    (d/'mock.c').write_text(mock)
    cmd=['cc','-std=c11','-O2','-Wall','-Wextra','-Werror','-I',str(d),'-I',str(fw),
         str(d/'mock.c'),str(fw/'smf_player.c'),'-o',str(d/'test')]
    subprocess.run(cmd,check=True)
    subprocess.run(cmd+['-DATARI_TRACKER','-fsanitize=undefined','-fno-sanitize-recover=all'],check=True)
    def run(data,count,duration,packets=0,mode=0,state=4,recovered=False):
        f=d/'LARGE.MID'
        f.write_bytes(data)
        assert bool(check(data)[0])==(recovered or (mode==0 and state==6))
        subprocess.run([str(d/'test'),str(f),str(mode),str(state),str(count),str(duration),str(packets),str(int(recovered))],check=True,timeout=15)
    end=b'\0\xff\x2f\0'
    note=b'\0\x90\x3c\x40'
    run(song(0,96,note+b'\x60\x80\x3c\0'+end),2,500000)
    run(song(0,96,note+end)+b'junk',1,0,recovered=True)
    run(song(0,96,note+end+bytes(6)),1,0,recovered=True)
    run(song(0,96,note),1,0,recovered=True)
    run(song(1,96,note,note+end),2,0,recovered=True)
    run(song(2,96,note,note+end),2,0,recovered=True)
    run(song(0,96,note+b'\x60\x80\x3c'),1,500000,recovered=True)
    run(song(0,96,note+b'\0\x90\x3c\xff'+end),1,0,recovered=True)
    for invalid in (b'\0\x90',note+b'\0\x90\x3c\xff'+note+end,
                    note+b'\0\xf0\x01\x7e',note+b'\0\xff\x51\x03\0',
                    note+b'\xff\xff\xff\xff\x01',note+b'\x85\x00\x90'):
        run(song(0,96,invalid),0,0,state=6)
    run(b'BAD HEADER DATA',0,0,state=6)
    track=note+b'\1\x3c\x40'*350000+end
    big=song(1,1000,track,b'\0\x99\x24\x50'+end)
    run(big,350002,175000000)
    port=Port()
    upload(port,d/'LARGE.MID','LARGE.MID','MIDI')
    assert port.command==b'END\n'
    run(big,350001,175000000,mode=5)
    for mode,state in [(1,5),(2,6),(4,6),(6,5)]:run(big,0,0,mode=mode,state=state)
    run(big[:-1],0,0,state=6)
    run(big[:-1]+b'\1',0,0,state=6)
    run(song(1,96,*([note+end]*128)),128,0)
    run(song(2,96,*([note+b'\x60\xff\x2f\0']*2)),2,1000000)
    run(song(0,0xe701,note+b'\x19\xff\x2f\0'),1,1000000)
    run(song(0,0xe364,note+b'\x97\x38\xff\x2f\0'),1,1001000)
    run(song(0,1,note+b'\xce\x10\xff\x2f\0'),1,5000000000)
    sx=b'\0\xf0\x05\x7e\x7f\x09\x01\xf7'
    run(song(2,96,sx+b'\0\xf0\x88\x01'+bytes(1024)+b'\xf7'+note+end),1,0,2)
    run(song(2,96,sx*1400+end),0,0,2800)
    tempo=b'\x60\xff\x51\3\x03\xd0\x90'
    run(song(1,96,tempo+end,note*20000+b'\x81\x40\x80\x3c\0'+end),20001,750000)
    demo=fw.parents[1]/'BIGTEST.MID'
    if demo.exists():run(demo.read_bytes(),19969,96000000)
    damaged=fw.parents[1]/'Recovery Playback Demo.mid'
    if damaged.exists():run(damaged.read_bytes(),19969,96000000,recovered=True)
    print('PASS streaming playback and upload')
