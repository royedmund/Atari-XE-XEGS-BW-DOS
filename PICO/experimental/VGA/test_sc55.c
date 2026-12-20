#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "sc55_setup.h"
typedef struct {unsigned count,waits,fail;uint8_t packets[8][4];atomic_uint *state;bool cancel,relaunch;} Capture;
static bool record(uint8_t cin,uint8_t a,uint8_t b,uint8_t c,void *ctx){
    Capture *x=ctx;
    unsigned n=x->count++;
    if(x->fail&&x->count==x->fail)return false;
    assert(n<8);
    x->packets[n][0]=cin;x->packets[n][1]=a;x->packets[n][2]=b;x->packets[n][3]=c;
    return true;
}
static void delay(unsigned ms,void *ctx){
    Capture *x=ctx;
    assert(ms>=20);x->waits++;
    if(x->cancel)atomic_store(x->state,SC55_NONE);
    if(x->relaunch)atomic_store(x->state,SC55_PENDING);
}
static unsigned last_status,last_note;
static bool otg_send(unsigned cin,unsigned st,unsigned a,unsigned b,bool verbose){
    (void)b;(void)verbose;assert(cin==st>>4);last_status=st;last_note=a;return true;
}
#include "multi.h"
int main(void){
    const uint8_t exact[8][4]={
        {4,0xf0,0x41,0x10},{4,0x42,0x12,0x40},{4,0x11,0x02,0x10},{6,0x1d,0xf7,0},
        {4,0xf0,0x41,0x10},{4,0x42,0x12,0x40},{4,0x10,0x02,0x10},{6,0x1e,0xf7,0}
    };
    for(unsigned s=SC55_NONE;s<=SC55_FAILED;s++){
        assert(sc55_can_play(s,true)==(s==SC55_SENT));
        assert(sc55_can_play(s,false)==(s!=SC55_PENDING&&s!=SC55_SENDING));
    }
    atomic_uint state=ATOMIC_VAR_INIT(SC55_NONE);
    Capture x={.state=&state};
    assert(sc55_service(&state,record,delay,&x)&&x.count==0);
    atomic_store(&state,SC55_PENDING);assert(sc55_busy(atomic_load(&state)));
    assert(sc55_service(&state,record,delay,&x));
    assert(x.count==8&&x.waits==2&&!memcmp(x.packets,exact,sizeof exact));
    assert(atomic_load(&state)==SC55_SENT&&!sc55_busy(atomic_load(&state)));
    assert(sc55_service(&state,record,delay,&x)&&x.count==8);
    sc55_reconnect(&state);assert(atomic_load(&state)==SC55_PENDING);
    x=(Capture){.state=&state,.fail=4};
    assert(!sc55_service(&state,record,delay,&x)&&x.count==4&&x.waits==0);
    assert(atomic_load(&state)==SC55_FAILED);
    assert(sc55_service(&state,record,delay,&x)&&x.count==4);
    sc55_reconnect(&state);assert(atomic_load(&state)==SC55_PENDING);
    x=(Capture){.state=&state,.cancel=true};
    assert(sc55_service(&state,record,delay,&x)&&atomic_load(&state)==SC55_NONE);
    sc55_reconnect(&state);assert(atomic_load(&state)==SC55_NONE);
    atomic_store(&state,SC55_PENDING);
    x=(Capture){.state=&state,.relaunch=true};
    assert(sc55_service(&state,record,delay,&x)&&atomic_load(&state)==SC55_PENDING);
    route_launch_default();
    RouteView config[16];route_view(config,false);
    assert(config[0].policy==ROUTE_AUTO&&config[1].policy==ROUTE_AUTO);
    route_scan_reset();
    route_scan(0x99,38,100,NULL);route_scan(0x94,65,100,NULL);
    route_scan(0x90,60,100,NULL);
    multi_begin(3); // piano mode, SRC 01 enters later but wins
    assert(multi_send(0xc4,0,0)&&multi_send(0x94,65,100));
    assert(parts[4].dest!=0&&parts[4].dest!=9&&owner==-1);
    assert(multi_send(0xc0,0,0)&&multi_send(0x90,60,100));
    assert(last_status==0x90&&last_note==60&&parts[0].dest==0);
    assert(multi_send(0x99,38,100)&&last_status==0x99&&last_note==40);
    assert(multi_send(0xc1,73,0)&&multi_send(0x91,72,100));
    assert(parts[1].dest!=0&&parts[1].dest!=9);
    // The public manual policy entry points remain intact.
    RouteView routes[16];route_view(routes,true);
    assert(routes[0].channel==0&&routes[9].channel==9);
    assert(route_cycle(2)&&multi_end()&&!route_suppresses(0x90,60));
    route_launch_default();route_scan_reset();
    route_scan(0xc0,73,0,NULL);route_scan(0x90,60,100,NULL);
    route_scan(0x92,64,100,NULL);
    multi_begin(3);
    assert(multi_send(0xc0,73,0)&&multi_send(0x90,60,100)&&parts[0].dest!=0);
    assert(multi_send(0x92,64,100)&&owner==2); // skip unsupported source 01
    assert(multi_end());
    route_launch_default();route_view(config,false);assert(config[0].policy==ROUTE_AUTO);
    static const unsigned gm[]={0,1,4,5,6,24,48,61,52,32,33,36};
    for(unsigned v=0;v<12;v++){
        route_scan_reset();
        route_scan(0x90,60,0,NULL); // note off
        route_scan(0xc1,0,0,NULL); // silent source
        route_scan(0x99,38,100,NULL);
        route_scan(0x9f,65,80,NULL); // earlier note on a later source
        route_scan(0xc3,gm[v],0,NULL);route_scan(0x93,60,90,NULL);
        multi_begin(4);
        assert(preferred==3);
        assert(multi_send(0x9f,65,80)&&parts[15].dest!=0&&parts[15].dest!=9);
        assert(multi_send(0xc3,gm[v],0)&&multi_send(0x93,60,90));
        route_view(routes,true);
        assert(routes[3].channel==0&&routes[3].patch==v&&owner==3);
        assert(multi_end());
    }
    assert(route_cycle(3));multi_begin(4);assert(preferred==15);
    assert(route_cycle(3));multi_begin(4);assert(preferred==3);
    assert(route_cycle(3));multi_begin(4);assert(preferred==15);
    route_launch_default();route_scan_reset();
    route_scan(0x99,38,100,NULL);
    route_scan(0xc0,73,0,NULL);route_scan(0x90,60,100,NULL); // flute
    route_scan(0xc6,40,0,NULL);route_scan(0x96,60,100,NULL); // violin
    route_scan(0xc7,56,0,NULL);route_scan(0x97,60,100,NULL); // trumpet
    multi_begin(4);assert(preferred==6);
    assert(multi_send(0xc6,40,0)&&multi_send(0x96,60,100));
    route_view(routes,true);assert(routes[6].channel==0&&routes[6].patch==6);
    assert(multi_send(0xc6,56,0)&&multi_send(0x96,64,90));
    route_view(routes,true);assert(routes[6].channel==0&&routes[6].patch==7);
    for(unsigned gm=0;gm<128;gm++){
        int voice=destination_voice(6,gm);assert(voice>=0&&voice<12);
    }
    assert(multi_end());
    route_scan_reset();route_scan(0x99,36,100,NULL);multi_begin(4);
    assert(preferred==-1&&multi_send(0x99,36,100)&&owner==-1);
    puts("PASS actual Roland SC-55 DT1 USB packets, checksums, delays, failure, reconnect, once-per-launch and cancelled sessions");
}
