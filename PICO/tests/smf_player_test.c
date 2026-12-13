#include "../firmware/smf_player.h"
#include <assert.h>
#include <stdio.h>
static unsigned count;static uint64_t elapsed;
static bool wait(uint64_t us,void *ctx){(void)ctx;elapsed+=us;return true;}
static bool send(uint8_t s,uint8_t a,uint8_t b,void *ctx){
    (void)ctx;(void)a;(void)b;assert(s==0x90||s==0x80);count++;return true;
}
int main(void){
    static const uint8_t song[]={
        'M','T','h','d',0,0,0,6,0,0,0,1,0,96,
        'M','T','r','k',0,0,0,12,
        0,0x90,60,90,96,0x80,60,0,0,0xff,0x2f,0
    };
    assert(smf_run(song,sizeof song,NULL,NULL,NULL)==0);
    assert(smf_run(song,sizeof song,wait,send,NULL)==0);
    assert(count==2&&elapsed==500000);
    assert(smf_run(song,sizeof song-1,NULL,NULL,NULL)==1);
    puts("SMF format 0 timing and truncation test passed");
    return 0;
}
