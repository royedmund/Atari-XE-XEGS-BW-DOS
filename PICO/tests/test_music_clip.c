#include "../firmware/music_clip.h"
#include <assert.h>
#include <stdio.h>
static music_clip m;
static unsigned count,fail,packets[256][4];
static bool send(uint8_t cin,uint8_t status,uint8_t a,uint8_t b,bool verbose){
    (void)verbose;assert(count<256);
    packets[count][0]=cin;packets[count][1]=status;packets[count][2]=a;packets[count][3]=b;
    return ++count!=fail;
}
static void event(uint8_t p[128],unsigned i,unsigned ms,unsigned s,unsigned a,unsigned b){
    uint8_t *e=p+8+i*5;e[0]=ms;e[1]=ms>>8;e[2]=s;e[3]=a;e[4]=b;
}
static void header(uint8_t p[128],unsigned n,unsigned loop,unsigned dur,unsigned gen){
    memset(p,0,128);p[0]=n;p[1]=loop;p[2]=dur;p[3]=dur>>8;p[4]=gen;
}
int main(void){
    uint8_t p[128],q[128];
    mc_reset(&m);
    header(p,4,0,100,1);
    event(p,0,0,0xc1,4,0);event(p,1,0,0x91,60,90);
    event(p,2,20,0xe1,0,96);event(p,3,60,0x81,60,0);
    assert(!mc_load(&m,1,p));assert(mc_load(&m,0,p));assert(mc_load(&m,0,p));
    p[12]=1;assert(!mc_load(&m,0,p));p[12]=0;
    assert(!mc_arm(&m,2));assert(mc_arm(&m,1));assert(mc_arm(&m,1));
    assert(!mc_load(&m,0,p));mc_tick(&m,1000,send);
    assert(count==2&&packets[0][1]==0xc1&&packets[1][1]==0x91);
    mc_tick(&m,1019,send);assert(count==2);mc_tick(&m,1020,send);assert(count==3);
    mc_tick(&m,1060,send);assert(count==4);
    mc_tick(&m,1100,send);assert(count==5&&packets[4][1]==0xe1&&packets[4][3]==64);
    assert(atomic_load(&m.state)==MC_DONE&&mc_arm(&m,1));mc_tick(&m,1101,send);assert(count==5);
    assert(!mc_load(&m,0,p));
    // New generation, loop, missing note-off is cleaned at loop boundary.
    header(p,2,1,100,2);event(p,0,0,0x99,36,100);event(p,1,0,0x99,38,0);
    assert(mc_load(&m,0,p)&&mc_arm(&m,2));
    mc_tick(&m,2000,send);assert(count==6);
    mc_tick(&m,2101,send);assert(count==7&&packets[6][1]==0x89&&m.start==2100);
    mc_tick(&m,2102,send);assert(count==8);
    atomic_store(&m.cancel,true);mc_tick(&m,2103,send);assert(count==9&&atomic_load(&m.state)==MC_DONE);
    // Require every page and chronological order across pages.
    header(p,25,0,100,3);for(unsigned i=0;i<24;i++)event(p,i,10+i,0x91,60,0);
    header(q,25,0,100,3);event(q,0,1,0x91,61,0);
    assert(mc_load(&m,0,p)&&!mc_arm(&m,3)&&mc_load(&m,1,q)&&!mc_arm(&m,3));
    q[4]=4;assert(!mc_load(&m,1,q));p[4]=4;event(q,0,50,0x91,61,0);
    assert(mc_load(&m,0,p)&&mc_load(&m,1,q)&&mc_arm(&m,4));
    mc_tick(&m,3000,send);mc_tick(&m,3099,send);assert(atomic_load(&m.position)==8);
    mc_tick(&m,3100,send);mc_tick(&m,3101,send);mc_tick(&m,3102,send);
    assert(atomic_load(&m.state)==MC_DONE&&count==9);
    // Max-sized editable grid: six pages.
    for(unsigned page=0;page<6;page++){
        header(p,144,0,200,5);
        for(unsigned i=0;i<24;i++)event(p,i,24*page+i,0x99,36,0);
        assert(mc_load(&m,page,p));
    }
    assert(m.mask==63&&mc_arm(&m,5));mc_disconnect(&m);
    assert(atomic_load(&m.state)==MC_ERROR&&!mc_load(&m,0,p));
    mc_reset(&m);
    header(p,1,0,100,6);event(p,0,0,0xb1,64,127);assert(!mc_load(&m,0,p));
    event(p,0,0,0xf0,0,0);assert(!mc_load(&m,0,p));
    event(p,0,100,0x91,60,90);assert(!mc_load(&m,0,p));
    event(p,0,0,0x91,60,90);p[127]=1;assert(!mc_load(&m,0,p));p[127]=0;
    assert(mc_load(&m,0,p)&&mc_arm(&m,6));fail=count+1;mc_tick(&m,UINT32_MAX-5,send);
    assert(atomic_load(&m.state)==MC_ERROR&&packets[count-1][1]==0x81);
    mc_reset(&m);header(p,2,0,100,7);event(p,0,0,0x91,60,90);event(p,1,10,0x81,60,0);
    assert(mc_load(&m,0,p)&&mc_arm(&m,7));fail=0;mc_tick(&m,UINT32_MAX-5,send);mc_tick(&m,4,send);
    assert(atomic_load(&m.position)==2);mc_tick(&m,94,send);assert(atomic_load(&m.state)==MC_DONE);
    // RD-6: a full eight-lane, sixteen-step pattern fits in 128 events.
    // Every repeated hit gets a release before the next trigger; stop/done
    // releases all eight remaining voices without changing the MUS1 ABI.
    static const unsigned rd6[]={36,40,45,50,39,51,46,42};
    mc_reset(&m);count=0;
    for(unsigned page=0;page<6;page++){
        header(p,128,0,1600,8);
        for(unsigned i=0;i<24&&page*24+i<128;i++){
            unsigned slot=page*24+i;
            event(p,i,100*(slot/8),0x99,rd6[slot%8],120);
        }
        assert(mc_load(&m,page,p));
    }
    assert(mc_arm(&m,8));
    for(unsigned step=0;step<16;step++)mc_tick(&m,1000+step*100,send);
    assert(count==248&&atomic_load(&m.position)==128);
    for(unsigned lane=0;lane<8;lane++){
        assert(packets[lane][1]==0x99&&packets[lane][2]==rd6[lane]);
        for(unsigned step=1;step<16;step++){
            unsigned i=8+(step-1)*16+lane*2;
            assert(packets[i][1]==0x89&&packets[i][2]==rd6[lane]);
            assert(packets[i+1][1]==0x99&&packets[i+1][2]==rd6[lane]);
        }
    }
    mc_tick(&m,2600,send);assert(count==256&&atomic_load(&m.state)==MC_DONE);
    for(unsigned i=248;i<256;i++)assert(packets[i][1]==0x89);
    for(unsigned ch=0;ch<16;ch++)for(unsigned j=0;j<16;j++)assert(!m.notes[ch][j]);
    puts("PASS RD-6 dense 128-slot clip, eight simultaneous voices and cleanup");
    puts("PASS MUS1 clip pages, retries, timing, loop, stop, wrap, bounds, errors and cleanup");
}
