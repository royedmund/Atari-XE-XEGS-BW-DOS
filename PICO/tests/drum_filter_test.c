#include "../firmware/drum_filter.h"
#include "../firmware/smf_player.h"
#include <assert.h>
#include <stdio.h>

typedef struct {bool mute; unsigned count; uint64_t us;} Run;
static bool delay(uint64_t us,void *p){((Run *)p)->us+=us;return true;}
static bool event(uint8_t status,uint8_t note,uint8_t velocity,void *p){
    Run *r=p;
    if(!drum_event_allowed(status,r->mute))return true;
    static const uint8_t messages[][3]={{0x90,60,99},{0x99,36,100},{0x99,38,0},{0x80,60,0}};
    unsigned i=r->count++;
    if(r->mute && i)i+=2;
    assert(i<4 && status==messages[i][0] && note==messages[i][1] && velocity==messages[i][2]);
    return true;
}
int main(void){
    for(unsigned s=128;s<240;s++){
        assert(drum_event_allowed(s,false));
        assert(drum_event_allowed(s,true)==(s%16!=9));
    }
    /* Two tracks, running status, and a drum event between melody events. */
    const uint8_t file[]={
        'M','T','h','d',0,0,0,6,0,1,0,2,0,96,
        'M','T','r','k',0,0,0,12,0,0x90,60,99,96,0x80,60,0,0,255,47,0,
        'M','T','r','k',0,0,0,11,24,0x99,36,100,24,38,0,0,255,47,0
    };
    for(int i=0;i<3;i++){
        Run r={i==1,0,0};
        assert(!smf_run(file,sizeof file,delay,event,&r));
        assert(r.us==500000 && r.count==(r.mute?2:4));
    }
    puts("PASS all channel voice statuses, merged tracks, running status and timing");
}
