#include "../firmware/gaia_session.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static gaia_session s;
static gaia_rx tx;
static unsigned writes,reads,now;
static bool pending,ignore_write,fail_tx,drop_full;
static uint8_t incoming[280],live[4][62];
static size_t incoming_n;

static bool synth_send(uint8_t cin,uint8_t a,uint8_t b,uint8_t c,bool verbose){
    (void)verbose;
    uint8_t p[]={cin,a,b,c};
    if(fail_tx)return false;
    int r=gaia_usb_feed(&tx,p,0);assert(r>=0);
    if(r!=1)return true;
    const uint8_t *m=tx.bytes;
    assert(m[0]==0xf0&&m[1]==0x41&&(m[2]==0x10||(m[2]==0x7f&&m[6]==0x11))&&m[3]==0&&m[4]==0&&m[5]==0x41);
    assert(m[7]==0x10&&m[8]==0&&m[9]<=3); /* no system or user-memory access */
    assert(gaia_checksum(m+7,tx.len-9)==m[tx.len-2]);
    if(m[6]==0x12){
        assert(tx.len==14&&m[9]>=1&&m[10]<62);writes++;
        if(!ignore_write)live[m[9]][m[10]]=m[11];
    }else{
        assert(m[6]==0x11&&tx.len==17);reads++;
        unsigned n=m[14],off=m[10];assert(n&&off+n<=(m[9]?62u:61u));
        if(drop_full&&n>16)return true;
        memcpy(incoming,m,11);incoming[2]=0x10;incoming[6]=0x12;
        memcpy(incoming+11,live[m[9]]+off,n);
        incoming[11+n]=gaia_checksum(incoming+7,4+n);
        incoming[12+n]=0xf7;incoming_n=n+13;pending=true;
    }
    return true;
}
static void run(void){
    unsigned deadline=now+30000;
    while(gaia_busy(&s)&&now<deadline){
        gaia_session_tick(&s,now,synth_send);
        if(pending){
            uint8_t usb[376];size_t n=gaia_usb_encode(incoming,incoming_n,0,usb,sizeof usb);
            pending=false;for(size_t i=0;i<n;i+=16){size_t k=n-i>16?16:n-i;gaia_session_receive(&s,usb+i*4,k*4);}
        }
        now+=5;
    }
    assert(!gaia_busy(&s));
}
static void setup(void){
    memset(&s,0,sizeof s);memset(&tx,0,sizeof tx);memset(live,0,sizeof live);
    atomic_store(&s.device,0x10);s.edit_valid=true;s.dump_started=true;s.dump.complete=25;s.dump.bytes=1683;
    for(unsigned b=0;b<4;b++){
        unsigned off,n;gaia_dump_layout(b,&off,&n);s.dump.coverage[b]=(uint8_t)n;
        for(unsigned i=0;i<n;i++)s.dump.data[off+i]=live[b][i]=i?64:0;
    }
    for(unsigned i=0;i<GAIA_EDIT_COUNT;i++){unsigned t,o,m;assert(gaia_edit_field(i,&t,&o,&m));s.original[i]=live[t][o];}
    writes=reads=now=0;pending=ignore_write=fail_tx=drop_full=false;
}
static void detail(unsigned reason,unsigned stage,unsigned block,unsigned off,unsigned expected,unsigned actual,unsigned wrote){
    uint8_t out[GAIA_REPLY],d[]={reason,stage,block,off,expected,actual,wrote};
    gaia_session_reply(&s,out);
    assert(out[5]==GS_ERROR&&out[8]==sizeof d&&!memcmp(out+10,d,sizeof d));
}
int main(void){
    setup();
    uint8_t reply[GAIA_REPLY];
    gaia_capability_reply(0,6,5,reply);
    assert(reply[5]==GS_DONE&&reply[7]==14&&reply[8]==4&&reply[12]==5&&reply[13]==1);
    assert(gaia_admit_reason(&s,0x3e,98,0)==0);
    assert(gaia_admit_reason(&s,0x3e,98,GG_FW)==GE_GATE_FW);
    assert(gaia_admit_reason(&s,0x3e,98,GG_RX)==GE_GATE_RX);
    assert(gaia_admit_reason(&s,0x3e,98,GG_FAULT)==GE_GATE_FAULT);
    assert(gaia_admit_reason(&s,0x3e,98,GG_PLAY)==GE_GATE_PLAY);
    assert(gaia_admit_reason(&s,0x3e,98,GG_LEASE)==GE_GATE_LEASE);
    assert(gaia_admit_reason(&s,0x3e,98,GG_LIVE)==GE_GATE_LIVE);
    assert(gaia_admit_reason(&s,0x3e,98,GG_XFER)==GE_GATE_XFER);
    assert(gaia_admit_reason(&s,0x3e,128,0)==GE_GATE_VALUE);
    assert(gaia_admit_reason(&s,0x47,0,0)==GE_GATE_COMMAND);
    assert(gaia_submit_aux(&s,0x3e,98));
    assert(gaia_admit_reason(&s,0x3e,98,0)==GE_GATE_BUSY);
    gaia_admission_reply(0x3e,98,GE_GATE_BUSY,reply);
    assert(reply[5]==GS_ERROR&&reply[7]==0x3e&&reply[10]==GE_GATE_BUSY&&reply[11]==255&&reply[12]==0x3e&&reply[13]==98&&reply[16]==2);
    assert(gaia_busy(&s)&&!writes);
    setup();atomic_store(&s.device,0);assert(gaia_admit_reason(&s,0x3e,98,0)==GE_GATE_DEVICE);

    setup();
    assert(!gaia_submit_aux(&s,0x20,7));assert(!gaia_submit_aux(&s,0x21,128));
    assert(!gaia_submit_aux(&s,0x47,0));assert(!gaia_submit_aux(&s,1,1));assert(!gaia_submit_aux(&s,14,0));
    assert(gaia_submit_aux(&s,0x21,65));run();
    assert(atomic_load(&s.state)==GS_DONE&&writes==1&&reads==3&&live[1][12]==65&&s.dump.data[128+12]==65);
    assert(gaia_submit(&s,12));run();assert(atomic_load(&s.state)==GS_DONE&&writes==2&&live[1][12]==64&&!s.undo_valid);
    assert(gaia_submit_aux(&s,0x21,70));run();assert(gaia_submit_aux(&s,0x3a,6));run();
    assert(gaia_submit(&s,13));run();assert(atomic_load(&s.state)==GS_DONE&&live[1][12]==64&&live[3][0]==0&&!s.undo_valid);
    unsigned prior=writes;assert(gaia_submit_aux(&s,0x21,64));run();assert(writes==prior);
    live[0][1]^=1;assert(gaia_submit_aux(&s,0x21,66));run();assert(atomic_load(&s.state)==GS_ERROR&&writes==prior&&!s.edit_valid&&!s.dump_started);detail(GE_COMMON_CHANGED,0,0,1,64,65,0);
    setup();live[1][2]^=1;assert(gaia_submit_aux(&s,0x21,66));run();assert(atomic_load(&s.state)==GS_ERROR&&!writes);detail(GE_TONE_CHANGED,2,1,2,64,65,0);
    setup();ignore_write=true;assert(gaia_submit_aux(&s,0x21,66));run();assert(atomic_load(&s.state)==GS_ERROR&&writes==1&&!s.edit_valid);detail(GE_VERIFY_CHANGED,5,1,12,66,64,1);
    setup();fail_tx=true;assert(gaia_submit_aux(&s,0x21,66));run();assert(atomic_load(&s.state)==GS_ERROR&&!writes);
    setup();s.edit_valid=false;assert(gaia_submit_aux(&s,0x21,66));run();assert(atomic_load(&s.state)==GS_ERROR&&!writes);
    setup();assert(gaia_submit_aux(&s,0x21,66));gaia_session_tick(&s,0,synth_send);
    pending=false;gaia_session_tick(&s,3000,synth_send);assert(atomic_load(&s.state)==GS_ERROR&&!writes&&!s.edit_valid);
    setup();assert(gaia_submit_aux(&s,0x21,66));gaia_session_tick(&s,0,synth_send);
    gaia_session_disconnect(&s);assert(atomic_load(&s.state)==GS_ERROR&&!s.edit_valid&&!writes);
    setup();drop_full=true;assert(gaia_submit_aux(&s,0x45,65));run();
    assert(atomic_load(&s.state)==GS_DONE&&writes==1&&reads==15&&live[3][0x19]==65);
    setup();drop_full=true;ignore_write=true;assert(gaia_submit_aux(&s,0x21,66));run();
    assert(writes==1);detail(GE_VERIFY_CHANGED,5,1,12,66,64,1);
    puts("PASS GAIA EDIT: allowlist, preflight, verified DT1, undo, restore, stale cache and failed verification");
}
