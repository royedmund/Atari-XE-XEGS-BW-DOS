"""Exercise SD playback routing with a simulated USB output."""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools'))
sys.path.insert(0,str(root))
from multi_demos import demo

program = r"""
#include <stdint.h>
#include <stdbool.h>
#include <assert.h>
#include <stdio.h>
#define ATARI_TRACKER
#include "sd_player.h"
static unsigned notes, drums, reads;
static uint64_t now;
static bool cancel_first, unplugged;
static uint64_t time_us_64(void){reads++;return now;}
static void sleep_us(unsigned us){assert(us<=2000);now+=us;}
#define HCD_SPEED_FULL 1
#define hcd_port_speed() (!unplugged)
typedef unsigned FIL,DIR,FRESULT,FSIZE_t,UINT;
typedef struct {unsigned fattrib;char fname[64];} FILINFO;
enum {FR_OK,FR_NO_PATH,FR_NO_FILE,AM_DIR=1,AM_HID=2,AM_SYS=4};
#define f_opendir(...) FR_NO_PATH
#define f_lseek(...) FR_NO_FILE
#define f_readdir(...) FR_NO_FILE
#define f_closedir(...) FR_OK
#define f_open(...) FR_NO_FILE
#define f_size(...) 0
#define f_lseek(...) FR_NO_FILE
#define f_read(...) FR_NO_FILE
#define f_close(...) FR_OK

static int piano,flute,snare,program,off;
static bool otg_send(unsigned cin,unsigned s,unsigned a,unsigned b,bool verbose){
    assert(cin==(s>>4));
    if(s==192){assert(a==(unsigned)program);program++;}
    if(s==144)piano++;
    if(s==128)off++;
    if(s==145)flute++;
    if(s==153){drums++;if(a==40)snare++;}
    return true;
}
#include "sd_player.c"
int main(void){
    FILE *f=fopen("AUTO12.MID","rb");assert(f);
    size=fread(storage.song,1,sizeof storage.song,f);fclose(f);
    for(unsigned mode=1;mode<=2;mode++)for(int mute=0;mute<2;mute++){
        piano=off=flute=drums=snare=program=0;
        set(MP_LOADED);meta_reset(&metadata,24000000);
        assert(mp_start_multi(mute,mode)&&mp_play()&&mp_state()==MP_DONE);
        assert(piano==(mode==2?48:16)&&off==piano&&flute==12);
        assert(program==(mode==2?12:4)&&drums==(mute?0:48)&&snare==(mute?0:12));
    }
    multi_begin(2); program=0;
    assert(multi_send(0x94,60,100)&&owner==4);
    assert(multi_send(0xb4,64,127));
    assert(multi_send(0x91,63,65)&&parts[1].dest==1);
    assert(multi_send(0xc4,73,0)&&owner==-1&&!parts[4].held[60]);
    assert(multi_send(0x94,61,80)&&parts[4].dest!=0);
    assert(multi_end());
    multi_begin(2);program=0;
    assert(multi_send(0x90,64,91)&&multi_end()&&owner==-1);
    assert(rd_note(35)==36&&rd_note(38)==40&&rd_note(44)==42&&rd_note(65)<0);
    puts("PASS all voices, channel swap, fallback, mute, program changes and release");
}
"""
if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as td:
        work = Path(td)
        (work / "pico").mkdir()
        for name in ("pico/stdlib.h", "otg_midi.h", "usb_hcd.h", "ff.h"):
            (work / name).touch()
        (work / 'test.c').write_text(program)
        (work / 'AUTO12.MID').write_bytes(demo(False))
        fw = root / 'firmware'
        subprocess.run(['cc', '-std=c11', '-fsanitize=undefined', '-I.', '-I', str(fw),
                        'test.c', str(fw / 'smf_player.c'), '-o', 'clock'], cwd=work, check=True)
        subprocess.run([str(work / 'clock')], cwd=work, check=True)
