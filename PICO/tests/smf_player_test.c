#include "../firmware/smf_player.h"
#include "../firmware/smf_sysex.h"
#include <string.h>
#include <assert.h>
#include <stdio.h>
static unsigned count;static uint64_t elapsed;
static bool wait(uint64_t us,void *ctx){(void)ctx;elapsed+=us;return true;}
static bool send(uint8_t s,uint8_t a,uint8_t b,void *ctx){
    (void)ctx;(void)a;(void)b;assert(s==0x90||s==0x80);count++;return true;
}
static unsigned sysex_count,packet_count;
static uint8_t wire[16][4];
static bool packet(uint8_t cin,uint8_t a,uint8_t b,uint8_t c,void *ctx){
    (void)ctx;assert(packet_count<16);
    uint8_t p[4]={cin,a,b,c};memcpy(wire[packet_count++],p,4);return true;
}
static bool sysex(const uint8_t *p,size_t n,void *ctx){
    sysex_count++;
    return !smf_sysex_allowed(p,n,false)||smf_sysex_packets(p,n,packet,ctx);
}
static bool fail_packet(uint8_t cin,uint8_t a,uint8_t b,uint8_t c,void *ctx){
    (void)cin;(void)a;(void)b;(void)c;(void)ctx;return false;
}
static bool fail_sysex(const uint8_t *p,size_t n,void *ctx){
    return smf_sysex_packets(p,n,fail_packet,ctx);
}
static unsigned waits,notes;
static bool check_delay(uint64_t us,void *ctx){
    static const uint64_t expected[]={166666,0,0,0,166667,166667,0};
    assert(waits<sizeof expected/sizeof expected[0]);
    assert(us==expected[waits++]);
    return !ctx || waits!=2;
}
static bool check_order(uint8_t s,uint8_t a,uint8_t b,void *ctx){
    (void)ctx;
    assert(s==0x90 && a==60+notes && b==90);
    notes++;
    return true;
}
static void test_simultaneous(void){
    /* Track zero wins ties and ends before track one at tick one.
     * PPQN 3 forces fractional microseconds across the chord. */
    static const uint8_t song[]={
        'M','T','h','d',0,0,0,6,0,1,0,2,0,3,
        'M','T','r','k',0,0,0,11,
        1,0x90,60,90,0,61,90,0,0xff,0x2f,0,
        'M','T','r','k',0,0,0,14,
        1,0x90,62,90,1,63,90,1,64,90,0,0xff,0x2f,0
    };
    assert(smf_run(song,sizeof song,check_delay,check_order,NULL)==0);
    assert(waits==7 && notes==5);
    waits=notes=0;
    assert(smf_run(song,sizeof song,check_delay,check_order,&waits)==2);
    assert(waits==2 && notes==1);
}
int main(void){
    test_simultaneous();
    static const uint8_t song[]={
        'M','T','h','d',0,0,0,6,0,0,0,1,0,96,
        'M','T','r','k',0,0,0,12,
        0,0x90,60,90,96,0x80,60,0,0,0xff,0x2f,0
    };
    assert(smf_run(song,sizeof song,NULL,NULL,NULL)==0);
    assert(smf_run(song,sizeof song,wait,send,NULL)==0);
    assert(count==2&&elapsed==500000);
    assert(smf_run(song,sizeof song-1,NULL,NULL,NULL)==1);
    /* GM reset, unrelated Yamaha message, note-on/off. */
    static const uint8_t gm[]={
        'M','T','h','d',0,0,0,6,0,0,0,1,0,96,
        'M','T','r','k',0,0,0,28,
        0,0xf0,5,0x7e,0x7f,9,1,0xf7,
        0,0xf0,5,0x43,0x73,0x11,0x50,0xf7,
        0,0x90,60,90,96,0x80,60,0,0,0xff,0x2f,0
    };
    count=0;elapsed=0;
    assert(smf_run(gm,sizeof gm,NULL,NULL,NULL)==0); /* channel-only path */
    assert(smf_run(gm,sizeof gm,wait,send,NULL)==0);
    assert(count==2&&elapsed==500000);
    count=0;elapsed=0;
    assert(smf_run_ex(gm,sizeof gm,NULL,NULL,NULL,NULL)==0);
    assert(smf_run_ex(gm,sizeof gm,wait,send,sysex,NULL)==0);
    assert(sysex_count==2&&count==2&&elapsed==500000&&packet_count==2);
    assert(!memcmp(wire[0],(uint8_t[]){4,0xf0,0x7e,0x7f},4));
    assert(!memcmp(wire[1],(uint8_t[]){7,9,1,0xf7},4));
    assert(smf_run_ex(gm,sizeof gm,NULL,NULL,fail_sysex,NULL)==3);
    assert(smf_run_ex(gm,sizeof gm-1,NULL,NULL,NULL,NULL)==1);
    uint8_t gs[]={0x41,0x10,0x42,0x12,0x40,0,0x7f,0,0x41,0xf7};
    assert(smf_sysex_allowed(gs,sizeof gs,false));
    gs[8]^=1;assert(!smf_sysex_allowed(gs,sizeof gs,false));
    uint8_t yam[]={0x43,0x73,0x11,0x50,0xf7};
    assert(!smf_sysex_allowed(yam,sizeof yam,false)&&smf_sysex_allowed(yam,sizeof yam,true));
    uint8_t short2[]={1,2,3,0xf7};
    packet_count=0;assert(smf_sysex_packets(short2,sizeof short2,packet,NULL));
    assert(!memcmp(wire[1],(uint8_t[]){6,3,0xf7,0},4));
    uint8_t short1[]={1,2,0xf7};
    packet_count=0;assert(smf_sysex_packets(short1,sizeof short1,packet,NULL));
    assert(!memcmp(wire[1],(uint8_t[]){5,0xf7,0,0},4));
    static const uint8_t split[]={
        'M','T','h','d',0,0,0,6,0,0,0,1,0,96,
        'M','T','r','k',0,0,0,15,
        0,0xf0,2,0x7e,0x7f,96,0xf7,3,9,1,0xf7,0,0xff,0x2f,0
    };
    elapsed=0;sysex_count=0;
    assert(smf_run(split,sizeof split,NULL,NULL,NULL)==0);
    assert(smf_run_ex(split,sizeof split,wait,NULL,sysex,NULL)==0);
    assert(elapsed==500000&&sysex_count==0);
    uint8_t malformed[sizeof gm];memcpy(malformed,gm,sizeof gm);
    malformed[29]=0x90; /* replaces EOX with invalid status */
    assert(smf_run_ex(malformed,sizeof malformed,NULL,NULL,NULL,NULL)==1);
    assert(smf_run(malformed,sizeof malformed,NULL,NULL,NULL)==1);
    /* Format 1 with unknown manufacturer, standalone F7 escape, and
     * notes in a separate track. Unknown contents do not alter timing. */
    static const uint8_t multi[]={
        'M','T','h','d',0,0,0,6,0,1,0,2,0,96,
        'M','T','r','k',0,0,0,19,
        0,0xf0,5,0,0x21,0x55,0x01,0xf7,
        48,0xf7,4,0xf2,1,2,0xf8,
        48,0xff,0x2f,0,
        'M','T','r','k',0,0,0,12,
        0,0x90,60,90,96,0x80,60,0,0,0xff,0x2f,0
    };
    count=0;elapsed=0;
    assert(smf_run(multi,sizeof multi,wait,send,NULL)==0);
    assert(count==2&&elapsed==500000);
    count=0;elapsed=0;sysex_count=0;packet_count=0;
    assert(smf_run_ex(multi,sizeof multi,wait,send,sysex,NULL)==0);
    assert(count==2&&elapsed==500000&&sysex_count==1&&packet_count==0);
    puts("PASS shared SMF timing, tolerant import, GM/GS policy, unknown SysEx, F7 escape, packet endings, split skip, invalid data and USB failure");
    return 0;
}
