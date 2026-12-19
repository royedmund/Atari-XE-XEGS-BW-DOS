#define HOST_VIDEO
#include "../firmware/wifi/vga.c"
#include "../firmware/wifi/console.h"
#include <assert.h>
#include <stdio.h>
static unsigned naws;
void telnet_out(const uint8_t *p,unsigned n){
    if(n==9&&p[4]==80)naws=p[6];
}
static unsigned pixel(unsigned y,unsigned x){
    return (pixels[y][x/10]>>(3*(x%10)))&7;
}
static void draw(void){
    unsigned pos;
    const uint8_t *s=console_cells(&pos);
    vga_render(s,console_attrs(),pos,true);
}
static void feed(const char *p){while(*p)console_raw(*p++);}
int main(void){
 for(int mode=21;mode<=26;mode++){
    init_frame(mode);
    for(int y=0;y<525;y++){
        unsigned h=syncs[y],v=(y==490||y==491)?0:1;
        for(int i=0;i<3;i++){
            unsigned s=h>>(2*i);
            assert(((s>>1)&1)==(i!=1));
            assert((s&1)==v);
        }
        if(y>=480)for(unsigned i=0;i<64;i++)assert(!pixels[y][i]);
    }
    for(int row=0;row<=29;row+=29){
        unsigned white=0;
        for(int y=row*16;y<row*16+16;y++)for(int x=0;x<640;x+=2){
            unsigned c=pixel(y,x);
            assert((c==0||c==7)&&pixel(y,x+1)==c);
            white+=c==7;
        }
        assert(white>100);
    }
    unsigned colors[]={7,3,6,2,5,1,4,0};
    for(int i=0;i<640;i++)assert(pixel(200,i)==colors[i/80]);
    if(mode>=25)continue;
    int offset=mode>22?0:32;
    console_size80(mode>22);
    console_feed(255);console_feed(253);console_feed(31);assert(naws==(mode>22?30:25));
    feed("\033[31;44m");
    for(int c=32;c<127;c++)console_feed(c);
    draw();
    for(int i=0;i<95;i++)for(int j=0;j<16;j++)for(int k=0;k<8;k++)
        assert(pixel(offset+16*(i/80)+j,8*(i%80)+k)==((radon[i][j]>>k)&1?1:4));
    feed("\033[2J\033[30;80H\033[7mZ\r\n");
    draw();
    unsigned row=offset+(naws-2)*16;
    for(int j=0;j<16;j++)for(int k=0;k<8;k++)
        assert(pixel(row+j,632+k)==((radon['Z'-32][j]>>k)&1?4:1));
    feed("\033[0m\033[2J\033[30;80H");
    draw();
    for(int k=632;k<640;k++)assert(pixel(row+16,k)==7);
    feed("\033[?25l");draw();assert(pixel(row+16,639)==0);
 }
 puts("PASS sync polarity, bars, glyphs, ANSI, 25/30 NAWS, inverse, scroll and cursor");
}
