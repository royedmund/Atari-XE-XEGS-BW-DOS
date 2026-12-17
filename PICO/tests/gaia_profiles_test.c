#include "../firmware/gaia_session.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static unsigned packets;
static bool send_request(uint8_t cin,uint8_t a,uint8_t b,uint8_t c,bool verbose){
    (void)verbose;
    if(!(packets++%2))assert(cin==4&&a==0xf0&&b==0x7e&&c==127);
    else assert(cin==7&&a==6&&b==1&&c==247);
    return true;
}
static void feed(gaia_session *s,const uint8_t *p,size_t n){
    uint8_t usb[32];
    size_t k=gaia_usb_encode(p,n,0,usb,sizeof usb);
    assert(k);
    for(size_t i=0;i<k;i++)gaia_session_receive(s,usb+i*4,4);
}
int main(void){
    gaia_session s={0};
    uint8_t out[76];
    for(unsigned i=1;i<=8;i++){
        assert(midi_profile_reply(&s,i,out));
        assert(out[5]==3&&out[7]==16&&out[8]==59&&out[10]==1&&out[11]==i&&out[68]==255);
        assert(midi_profile_reply(&s,0,out)&&out[11]==i);
        assert(!gaia_submit(&s,6));
    }
    assert(!out[15] && (out[12]&32) && (out[12]&128) && !packets);
    assert(!midi_profile_reply(&s,126,out));
    assert(midi_profile_reply(&s,127,out)&&!out[11]);
    uint8_t id[]={0xf0,126,16,6,2,65,65,2,0,0,0,3,0,0,247};
    assert(gaia_submit(&s,15));
    assert(!midi_profile_reply(&s,3,out));
    gaia_session_tick(&s,0,send_request);
    uint8_t short_id[]={240,126,16,6,2,65,247};
    feed(&s,short_id,sizeof short_id);
    assert(gaia_busy(&s));
    feed(&s,id,sizeof id);
    gaia_session_reply(&s,out);
    assert(out[5]==3&&out[7]==15&&out[11]==1&&out[68]==16);
    assert(midi_profile_reply(&s,0,out)&&out[11]==1&&out[68]==16);
    assert(!gaia_submit(&s,6)); /* identification does not enable GAIA edits */
    id[6]=66;
    assert(gaia_submit(&s,15));
    gaia_session_tick(&s,1,send_request);
    feed(&s,id,sizeof id);
    gaia_session_reply(&s,out);
    assert(out[5]==3&&!out[11]&&!memcmp(out+22,id,sizeof id));
    const uint8_t extended[]={240,126,16,6,2,0,32,107,1,2,3,4,5,6,7,8,247};
    assert(gaia_submit(&s,15));
    gaia_session_tick(&s,2,send_request);
    feed(&s,extended,sizeof extended);
    gaia_session_reply(&s,out);
    assert(!out[11]&&out[15]==3&&!memcmp(out+16,extended+5,3));
    assert(midi_profile_reply(&s,5,out)&&gaia_submit(&s,15));
    gaia_session_tick(&s,3,send_request);
    gaia_session_tick(&s,3004,send_request);
    gaia_session_reply(&s,out);
    assert(out[5]==4&&midi_profile_reply(&s,0,out)&&!out[11]);
    assert(midi_profile_reply(&s,7,out));
    gaia_session_disconnect(&s);
    assert(midi_profile_reply(&s,0,out)&&!out[11]&&packets==8);
    puts("PASS profile discovery, manual routing, unknown IDs, timeout, disconnect");
}
