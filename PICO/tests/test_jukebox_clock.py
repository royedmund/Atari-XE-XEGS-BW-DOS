"""Exercise production SD player deadlines with deterministic clock and USB costs."""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools'))
from build_rd6_test import build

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
static bool otg_send(unsigned cin,unsigned s,unsigned a,unsigned b,bool verbose){
    if(s==0x90){
        // Previous note-off is sent first at the same tick.
        assert(now==notes*500000ULL+(notes?300:0));
        notes++;
        if(cancel_first)mp_stop();
    }
    if(s==0x99)drums++;
    now+=300; // simulated USB overhead, included in absolute deadlines
    return true;
}
#include "sd_player.c"
int main(void){
    FILE *f=fopen("RD6TEST.MID","rb");assert(f);
    size=fread(storage.song,1,sizeof storage.song,f);fclose(f);
    Clock clock={0};
    assert(wait_us(0,&clock)&&reads==0);
    unplugged=true;assert(!wait_us(0,&clock));unplugged=false;
    for(int i=0;i<3;i++){
        cancel_first=i==2;
        now=notes=drums=0;
        set(MP_LOADED);meta_reset(&metadata,16000000);
        assert(mp_start_filtered(i==1)&&mp_play());
        if(cancel_first){
            assert(mp_state()==MP_STOPPED&&notes==1&&!drums);
        }else{
            assert(mp_state()==MP_DONE&&notes==32&&drums==(i?0:32));
            assert(now==16000000+49*300); // final note-off and all-channel cleanup
        }
    }
    puts("PASS 16 seconds with drums on/off, USB cost, same-tick stop and disconnect");
}
"""
if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as td:
        work = Path(td)
        (work / "pico").mkdir()
        for name in ("pico/stdlib.h", "otg_midi.h", "usb_hcd.h", "ff.h"):
            (work / name).touch()
        (work / 'test.c').write_text(program)
        (work / 'RD6TEST.MID').write_bytes(build())
        fw = root / 'firmware'
        subprocess.run(['cc', '-std=c11', '-fsanitize=undefined', '-I.', '-I', str(fw),
                        'test.c', str(fw / 'smf_player.c'), '-o', 'clock'], cwd=work, check=True)
        subprocess.run([str(work / 'clock')], cwd=work, check=True)
