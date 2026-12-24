#define HOST_VIDEO
#include "vga.c"
#include "decode_rgb.h"
#include <assert.h>
#include <stdio.h>
bool vga_start(unsigned cmd){init_frame(cmd);return true;}
void vga_stop(void){}
static unsigned pixel(unsigned x,unsigned y){
    return base_pixel(x,y);
}
static void check(unsigned row,unsigned col,const char *s){
    for(unsigned i=0;s[i];i++)for(unsigned y=0;y<16;y++)for(unsigned x=0;x<8;x++){
        unsigned bits=font_vt100[(unsigned char)s[i]-32][y];
        assert(pixel((col+i)*8+x,row*16+y)==((bits>>x&1)?7:4));
    }
}
int main(void){
    assert(vg_control(250,89)&&vg_multi_active()&&vg_tree_active());
    vg_sc55_setup(1);check(1,49,"SC-55 CH 1/10: PENDING");
    vg_sc55_setup(2);check(1,49,"SC-55 CH 1/10: SENDING");
    vg_sc55_setup(3);check(1,49,"SC-55 CH 1/10 OFF: SENT");
    uint8_t list[40]={0};list[5]=1;memcpy(list+8,"/MIDI",5);vg_directory(2,0,list);
    vg_sc55_setup(3);check(1,2,"/MIDI");check(1,49,"SC-55 CH 1/10 OFF: SENT");
    vg_sc55_setup(4);check(1,49,"SC-55 SETUP FAILED");
    assert(vg_control(251,0));
    assert(vg_control(250,88)&&!vg_multi_active());vg_sc55_setup(3);
    check(1,49,"                       ");
    assert(vg_control(251,0));
    assert(vg_control(250,93)&&vg_multi_active()&&vg_tree_active());
    vg_sc55_setup(3);check(1,49,"SC-55 OFF / EMT / GM2 SENT");
    assert(vg_control(251,0));
    assert(vg_control(250,94)&&!vg_multi_active()&&vg_tree_active());
    assert(vg_saa_mode()==256);check(5,48,"> F01  BRIGHT PIANO");
    assert(vg_control(248,251)&&vg_saa_mode()==507);check(16,48,"> F12  SLAP BASS");
    assert(!vg_control(248,12)&&vg_control(251,0)&&!vg_saa_mode());
    puts("PASS SC-55 setup status in shared white/blue VGA top bar, directory refresh and VGAMUSIC isolation");
}
