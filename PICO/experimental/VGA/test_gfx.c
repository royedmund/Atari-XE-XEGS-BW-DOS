#define HOST_VIDEO
#include "../../firmware/wifi/vga.c"
#include "decode_rgb.h"
#include <assert.h>
#include <stdio.h>
bool vga_start(unsigned cmd){init_frame(cmd);return true;}
void vga_stop(void){}
static uint8_t p[84];
static void coords(unsigned x,unsigned y,unsigned xx,unsigned yy,unsigned c){
    memset(p,0,sizeof p);
    unsigned v[]={x,y,xx,yy};
    for(unsigned i=0;i<4;i++){p[2*i]=v[i]&255;p[2*i+1]=v[i]>>8;}
    p[8]=c;
}
int main(void){
    init_frame(31);
    for(unsigned y=0;y<480;y++)for(unsigned x=0;x<640;x++)assert(raw_pixel(x,y)==0);
    coords(0,0,0,0,64);assert(vga_gfx_draw(0,p));
    coords(639,479,0,0,255);assert(vga_gfx_draw(1,p));
    assert(raw_pixel(639,479)==255&&raw_pixel(638,479)==64);
    coords(1,0,8,7,7);assert(vga_gfx_draw(2,p));
    for(unsigned i=0;i<8;i++)assert(raw_pixel(1+i,i)==7);
    coords(16,16,39,39,56);assert(vga_gfx_draw(3,p));
    assert(raw_pixel(16,30)==56&&raw_pixel(39,39)==56&&raw_pixel(17,30)==64);
    coords(16,16,39,39,56);assert(vga_gfx_draw(4,p));
    for(unsigned y=16;y<=39;y++)for(unsigned x=16;x<=39;x++)assert(raw_pixel(x,y)==56);
    coords(80,80,8,0,255);assert(vga_gfx_draw(5,p));
    assert(raw_pixel(88,80)==255&&raw_pixel(80,72)==255&&raw_pixel(80,80)==64);
    assert(vga_gfx_draw(6,p));assert(raw_pixel(80,80)==255&&raw_pixel(80,88)==255);
    coords(0,0,639,0,7);assert(vga_gfx_draw(6,p)); // clipping to frame
    coords(0,0,0,0,0);assert(vga_gfx_draw(0,p));
    coords(0,0,0,0,7);assert(vga_gfx_draw(1,p));
    coords(1,0,0,0,56);assert(vga_gfx_draw(1,p)); // third colour replaces minority
    assert(raw_pixel(0,0)==56&&raw_pixel(1,0)==56&&raw_pixel(2,0)==0);
    uint32_t w=pixels[0][0];assert(vga_gfx_draw(1,p)&&pixels[0][0]==w);
    memset(p,0,sizeof p);p[0]=216;p[1]=1;p[2]=8; // y=472
    for(unsigned i=0;i<80;i++)p[4+i]=(uint8_t)(3*i);
    assert(vga_gfx_draw(7,p));
    for(unsigned y=472;y<480;y++)for(unsigned x=0;x<640;x++)assert(raw_pixel(x,y)==3*(x/8));
    p[2]=9;assert(!vga_gfx_draw(7,p));assert(raw_pixel(639,479)==237);
    coords(640,0,0,0,255);assert(!vga_gfx_draw(1,p));
    coords(0,0,1,1,255);p[83]=1;assert(!vga_gfx_draw(4,p));
    assert(!vga_gfx_draw(8,p));
    memset(p,0,sizeof p);p[0]=3;p[1]=4;p[2]=7;p[3]=192;p[4]='A';
    assert(vga_gfx_draw(8,p));
    for(unsigned yy=0;yy<16;yy++)for(unsigned xx=0;xx<8;xx++)
        assert(raw_pixel(4*8+xx,3*16+yy)==((font_vt100['A'-32][yy]>>xx&1)?7:192));
    p[1]=79;p[5]='B';assert(!vga_gfx_draw(8,p));
    // Every DMA word retains the correct terminal token (including last column).
    for(unsigned y=0;y<480;y++)for(unsigned col=0;col<80;col++)
        assert((pixels[y][col]>>30)==(col==79?3:2));
    puts("PASS GFX1 pixel/line/box/circle/row, clipping, colour sharing, rejection and DMA tokens");
}
