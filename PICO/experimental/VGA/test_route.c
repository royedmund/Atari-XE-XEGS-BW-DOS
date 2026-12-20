#include <assert.h>
#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
static unsigned sent,last_s,last_a,last_b,program0;
static bool otg_send(unsigned cin,unsigned s,unsigned a,unsigned b,bool verbose){
    (void)verbose;
    assert(cin==(s>>4)&&a<128&&b<128);
    sent++;last_s=s;last_a=a;last_b=b;
    if(s==192)program0=a;
    return true;
}
#include "multi.h"
int main(void){
    RouteView r[16];
    route_reset();route_view(r,false);
    for(unsigned i=0;i<16;i++)assert(r[i].policy==ROUTE_AUTO&&r[i].channel==255&&r[i].patch==255);
    assert(!route_cycle(9)&&!route_cycle(16));
    assert(route_cycle(0)); // SC-55 only
    assert(route_cycle(4)&&route_cycle(4)); // EMT-10 preference
    assert(route_cycle(5)&&route_cycle(5)); // new preference clears old
    route_view(r,false);
    assert(r[4].policy==ROUTE_AUTO&&r[5].policy==ROUTE_EMT);
    assert(route_cycle(5)); // mute
    assert(route_cycle(4)&&route_cycle(4)); // reinstate preferred 4
    route_scan_reset();
    route_scan(0x99,38,100,NULL);route_scan(0x99,65,100,NULL);
    multi_begin(4);
    assert(multi_send(0x90,60,100)&&parts[0].dest>0&&parts[0].dest!=9);
    assert(multi_send(0x92,62,100)&&parts[2].dest>0&&parts[2].dest!=9);
    assert(parts[0].dest!=parts[2].dest&&owner==-1);
    assert(multi_send(0xc4,49,0));
    assert(multi_send(0x94,64,100)&&owner==4&&last_s==144&&program0==6);
    route_view(r,true);
    assert(r[4].channel==0&&r[4].patch==6&&r[0].channel==parts[0].dest);
    unsigned n=sent;
    assert(route_suppresses(0x95,60)&&multi_send(0x95,60,100)&&sent==n&&parts[5].dest==255);
    assert(multi_send(0x99,38,100)&&last_s==153&&last_a==40&&last_b==100);
    n=sent;assert(multi_send(0x99,65,100)&&sent==n+1&&last_s==0x9f&&last_a==65);
    assert(multi_send(0x89,65,0)&&last_s==0x8f&&last_a==65);
    assert(multi_send(0x99,38,0)&&last_s==0x99&&last_a==40&&last_b==0);
    assert(multi_send(0x9f,72,90)&&parts[15].dest!=15&&parts[15].dest!=9);
    route_view(r,true);assert(r[9].channel==9&&r[9].patch==40);
    assert(multi_send(0xc4,73,0)&&owner==-1);
    assert(multi_send(0x94,66,100)&&parts[4].dest==0&&program0==8);
    route_view(r,true);assert(r[4].patch==8&&r[4].channel==0);
    route_view(r,false);assert(r[4].channel==255&&r[4].policy==ROUTE_EMT);
    assert(multi_end());
    // Original automatic mode ignores session overrides.
    multi_begin(2);assert(multi_send(0x90,60,80)&&owner==0);
    assert(multi_send(0x95,65,80)&&parts[5].dest!=255);
    assert(multi_end());
    route_reset();multi_begin(3);assert(multi_send(0xc4,49,0));
    assert(multi_send(0x94,64,90)&&parts[4].dest!=0);
    route_reset();
    const unsigned voices[]={36,40,45,50,42,46,39,51};
    for(unsigned i=0;i<8;i++){
        route_scan_reset();route_scan(0x99,35,80,NULL);
        route_scan(0x99,voices[i],90,NULL);route_scan(0x99,36,70,NULL);
        multi_begin(4);assert(split_kit&&drum_key==(int)voices[i]);
        assert(multi_send(0x99,voices[i],90)&&last_s==0x99&&last_a==voices[i]);
        assert(multi_send(0x89,voices[i],55)&&last_s==0x89&&last_a==voices[i]);
        assert(multi_send(0x99,35,80)&&last_s==0x9f&&last_a==35);
    }
    route_scan_reset();route_scan(0x99,65,90,NULL);multi_begin(4);
    assert(drum_key<0&&split_kit&&multi_send(0x99,65,90)&&last_s==0x9f);
    puts("PASS fixed DIN channels, manual preferences, exclusive EMT assignment, source mute, drum map, patch telemetry and legacy mode");
}
