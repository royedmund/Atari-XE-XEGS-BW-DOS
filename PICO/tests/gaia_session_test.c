#include "../firmware/gaia_session.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
static unsigned sent;static bool send_ok(uint8_t c,uint8_t a,uint8_t b,uint8_t d,bool v){(void)c;(void)a;(void)b;(void)d;(void)v;sent++;return true;}
static void fragment(gaia_session *s,unsigned off,unsigned len,bool bad,bool conflict){
    uint8_t msg[280]={0xf0,0x41,0x10,0,0,0x41,0x12,0x10,0},usb[376];
    msg[9]=off/128;msg[10]=off%128;
    for(unsigned i=0;i<len;i++)msg[11+i]=(off+i)&127;
    if(conflict)msg[11]^=1;
    msg[11+len]=gaia_checksum(msg+7,4+len)^(bad?1:0);
    msg[12+len]=0xf7;
    size_t count=gaia_usb_encode(msg,len+13,0,usb,sizeof usb);
    assert(count);
    for(size_t i=0;i<count;i+=16){size_t k=count-i>16?16:count-i;gaia_session_receive(s,usb+i*4,k*4);}
}
static void dump_test(void){
    gaia_session s={0};uint8_t r[GAIA_REPLY],req[17];
    const uint8_t expected[]={0xf0,0x41,0x7f,0,0,0x41,0x11,0x10,0,0,0,0,0,0x1d,0,0x53,0xf7};
    assert(gaia_dump_request(req)==17&&!memcmp(req,expected,17));
    atomic_store(&s.device,0x10);
    assert(gaia_submit(&s,6));gaia_session_tick(&s,0,send_ok);
    fragment(&s,0,61,true,false);assert(s.dump.bytes==0&&s.dump.rejected==1);
    fragment(&s,0,30,false,false);fragment(&s,0,30,false,false);
    fragment(&s,0,30,false,true);assert(s.dump.bytes==30&&s.dump.rejected==2);
    fragment(&s,30,31,false,false);assert(s.dump.complete==1);
    fragment(&s,120,1,false,false);assert(s.dump.rejected==3);
    for(int b=24;b>=1;b--){unsigned o,n;assert(gaia_dump_layout(b,&o,&n));fragment(&s,o,n,false,false);}
    gaia_session_reply(&s,r);assert(r[5]==GS_DONE&&r[8]==GAIA_DUMP_SUMMARY&&r[10]==25&&r[12]==3&&r[13]==0);
    assert(s.edit_valid&&s.original[1]==12&&s.original[13+1]==12);
    assert(gaia_submit(&s,7));gaia_session_tick(&s,2,send_ok);gaia_session_reply(&s,r);
    assert(r[5]==GS_DONE&&r[8]==61&&r[10]==0&&r[70]==60);
    assert(gaia_submit(&s,6));gaia_session_tick(&s,10,send_ok);
    fragment(&s,128,62,false,false);
    /* Observed hardware pattern: alternating arp pages with 60/66 bytes. */
    fragment(&s,12*128,8,false,false);
    for(unsigned page=14;page<=28;page+=2)fragment(&s,page*128,60,false,false);
    assert(s.dump.bytes==550&&s.dump.complete==2);
    gaia_session_tick(&s,3010,send_ok);gaia_session_reply(&s,r);
    assert(r[5]==GS_ERROR&&r[8]==GAIA_DUMP_SUMMARY&&r[10]==2&&r[13]==1);
    assert(gaia_submit(&s,7));gaia_session_tick(&s,3011,send_ok);gaia_session_reply(&s,r);assert(r[5]==GS_ERROR);
    assert(gaia_submit(&s,8));gaia_session_tick(&s,3012,send_ok);gaia_session_reply(&s,r);assert(r[5]==GS_DONE&&r[8]==62);
    assert(gaia_submit(&s,11));gaia_session_tick(&s,4000,send_ok);
    for(unsigned ms=4021;gaia_busy(&s)&&ms<14000;ms+=21){
        gaia_session_tick(&s,ms,send_ok);
        if(s.repair_pending&&s.repair_at==ms&&s.repair_tries==1)
            fragment(&s,s.repair_off,s.repair_len,false,false);
    }
    gaia_session_reply(&s,r);assert(r[5]==GS_DONE&&s.dump.bytes==1683&&s.dump.complete==25);
    assert(gaia_submit(&s,8));gaia_session_tick(&s,14000,send_ok);
    gaia_session_reply(&s,r);assert(r[5]==GS_DONE&&r[8]==62&&r[71]==61);
    assert(gaia_submit(&s,6));gaia_session_tick(&s,15000,send_ok);
    fragment(&s,128,62,false,false);gaia_session_tick(&s,18000,send_ok);
    assert(gaia_submit(&s,11));gaia_session_tick(&s,18001,send_ok);
    gaia_session_tick(&s,18021,send_ok);assert(s.repair_pending&&s.repair_tries==1);
    gaia_session_tick(&s,18171,send_ok);assert(s.repair_tries==2);
    gaia_session_tick(&s,18321,send_ok);assert(!s.repair_pending);
    gaia_session_tick(&s,28001,send_ok);gaia_session_reply(&s,r);
    assert(r[5]==GS_ERROR&&r[13]==1&&s.dump.bytes==62);
}
int main(void){dump_test();sent=0;gaia_session s={0};uint8_t reply[GAIA_REPLY],pack[112];const uint8_t id[]={0xf0,0x7e,0x10,6,2,0x41,0x41,2,0,0,0,3,0,0,0xf7};assert(!gaia_submit(&s,2));assert(gaia_submit(&s,1));assert(!gaia_submit(&s,1));gaia_session_tick(&s,10,send_ok);assert(sent==2);gaia_session_reply(&s,reply);assert(reply[5]==GS_WAIT);size_t k=gaia_usb_encode(id,sizeof id,0,pack,sizeof pack);gaia_session_receive(&s,pack,k*4);gaia_session_reply(&s,reply);assert(reply[5]==GS_DONE&&reply[6]==0x10);assert(gaia_submit(&s,2));gaia_session_tick(&s,11,send_ok);gaia_session_tick(&s,3012,send_ok);gaia_session_reply(&s,reply);assert(reply[5]==GS_ERROR);assert(gaia_submit(&s,3));gaia_session_tick(&s,3013,send_ok);gaia_session_disconnect(&s);assert(!gaia_submit(&s,2));gaia_session_reply(&s,reply);assert(reply[5]==GS_ERROR&&!reply[6]);puts("GAIA session: queue, identity, timeout, disconnect PASS");}
