#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "sc55_setup.h"
// Capture the same USB-MIDI packets sent by the Pico worker. Reassemble
// complete messages independently of the firmware checksum generator.
static unsigned cc,frames,len,ms,last,data1,events;
static uint8_t bytes[12];
static bool packet(uint8_t cin,uint8_t a,uint8_t b,uint8_t c,void *ctx){
    if(ctx)return false;
    if(cin==11){
        assert(cc<32&&a==176+cc/2&&b==(cc%2?120:64)&&!c);
        cc++;return true;
    }
    assert(cc==32&&cin>=4&&cin<=7&&len<=9);
    bytes[len++]=a;
    if(cin!=5)bytes[len++]=b;
    if(cin==4||cin==7)bytes[len++]=c;
    if(cin==4)return true;
    static const uint8_t gm[]={240,126,127,9,3,247};
    static const uint8_t panel[]={8,24,65,80,96,112};
    if(!frames)assert(len==6&&!memcmp(bytes,gm,6));
    else if(frames<=16){
        uint8_t expected[]={240,65,16,66,18,64,15+frames,2,16,31-frames,247};
        assert(len==11&&!memcmp(bytes,expected,11));
    }else{
        assert(frames<23);
        uint8_t expected[]={240,67,115,17,17,panel[frames-17],247};
        assert(len==7&&!memcmp(bytes,expected,7));
    }
    len=0;frames++;return true;
}
static void delay(unsigned n,void *ctx){(void)ctx;if(frames)assert(n>=40);ms+=n;}
static bool otg_send(unsigned cin,unsigned s,unsigned a,unsigned b,bool verbose){
    (void)verbose;assert(cin==s>>4&&a<128&&b<128);
    last=s;data1=a;events++;return true;
}
#include "multi.h"
int main(void){
    atomic_uint state=SC55_PENDING;
    atomic_store(&gaia_setup_mode,true);
    assert(!sc55_service(&state,packet,delay,&state)&&state==SC55_FAILED);
    assert(!sc55_can_play(state,true));
    sc55_reconnect(&state);
    assert(sc55_service(&state,packet,delay,NULL)&&state==SC55_SENT);
    assert(frames==23&&cc==32&&len==0&&ms>=1000);
    assert(sc55_service(&state,packet,delay,NULL)&&frames==23);
    route_launch_default();route_scan_reset();
    route_scan(0xc0,48,0,NULL);route_scan(0x90,60,88,NULL);
    route_scan(0xc4,0,0,NULL);route_scan(0x94,67,96,NULL);
    multi_begin(6);assert(preferred==4&&!split_kit);
    assert(multi_send(0xc0,48,0)&&multi_send(0x90,60,88)&&last==0x91);
    assert(multi_send(0x94,67,96)&&last==0x90&&owner==4);
    assert(multi_send(0xc4,73,0)&&owner==4);
    assert(multi_send(0x84,67,0)&&last==0x80);
    assert(multi_send(0x94,69,90)&&last==0x94&&owner<0);
    assert(multi_send(0x99,35,96)&&last==0x9f&&data1==36);
    assert(multi_send(0x99,36,96));unsigned n=events;
    assert(multi_send(0x89,35,0)&&events==n);
    assert(multi_send(0x99,36,0)&&last==0x9f&&data1==36&&events==n+1);
    assert(multi_send(0x99,38,96)&&last==0x9f&&data1==40);
    assert(multi_send(0x99,64,96)&&last==0x99&&data1==64);
    RouteView v[16];route_view(v,true);assert(v[9].channel==9&&v[9].patch==64);
    assert(multi_send(0x89,64,0)&&last==0x89);
    assert(multi_end());
    route_scan_reset();route_scan(0xc0,48,0,NULL);route_scan(0x90,60,88,NULL);
    multi_begin(5);assert(preferred<0);
    multi_begin(6);assert(preferred==0);
    assert(multi_send(0xc0,48,0)&&multi_send(0x90,60,88)&&owner==0);
    assert(multi_end()&&owner<0);
    assert(route_cycle(0));multi_begin(6);assert(preferred<0);
    puts("PASS GAIA rig 23 SysEx messages, USB recovery, priority, drum split, aliases and program changes");
}
