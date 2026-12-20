#define HOST_VIDEO
#include "../../firmware/wifi/vga.c"
#include <assert.h>
bool vga_start(unsigned cmd){init_frame(cmd);return true;}
void vga_stop(void){}
int main(void){
    assert(!vg_control(252,0));
    assert(vg_control(250,86));
    uint8_t r[40]={0};
    r[5]=64;
    vg_directory(2,0,r);
    for(unsigned i=1;i<=64;i++){
        snprintf((char *)r+8,32,"TRACK%02u.MID",i);
        vg_directory(2,i,r);
    }
    for(unsigned i=0;i<64;i++){
        assert(vg_control(252,i));
        assert(selected_v==i&&page_v==i/14);
    }
    assert(strcmp(item_v(63),"TRACK64.MID")==0);
    assert(vg_control(253,15)&&vg_control(254,6)&&vg_control(255,2));
    memcpy(r+4,"01:2202:44",10);r[14]=10;vg_time(r);
    assert((pixels[23*16][49]&255)==2*28);
    assert(vg_control(251,0)&&!jukebox);
    puts("PASS VGA paging, time and teardown");
}
