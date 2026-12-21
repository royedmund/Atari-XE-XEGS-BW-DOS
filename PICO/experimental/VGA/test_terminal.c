#define HOST_VIDEO
#include "vga.c"
#include "decode_rgb.h"
#include "console.h"
#include <assert.h>
#include <stdio.h>
bool vga_start(unsigned cmd){init_frame(cmd);return true;}
void vga_stop(void){}
static uint8_t output[512];
static unsigned used;
void telnet_out(const uint8_t *data,unsigned n){
    assert(used+n<=sizeof output);
    memcpy(output+used,data,n);used+=n;
}
static void feed(const char *s){while(*s)console_raw((uint8_t)*s++);}
static void expect(const char *s,unsigned n){assert(used==n&&!memcmp(output,s,n));used=0;}
static unsigned cursor(void){unsigned pos;console_cells(&pos);return pos;}
static unsigned ch(unsigned r,unsigned c){unsigned pos;return console_cells(&pos)[r*80+c];}
static void row(unsigned r,const char *s){
    for(unsigned i=0;s[i];i++)assert(ch(r,i)==(unsigned)(s[i]-32));
}
static unsigned pixel(unsigned x,unsigned y){return base_pixel(x,y);}
static void draw(bool phase){
    unsigned pos;const uint8_t *s=console_cells(&pos);
    vga_terminal_effects(console_reverse(),phase);
    vga_render(s,console_attrs(),pos,true);
}
static void ansi_test(void){
    console_size80(false);console_ansi(true);init_frame(28);
    const uint8_t req[]={255,250,24,1,255,240};
    for(unsigned i=0;i<sizeof req;i++)console_feed(req[i]);
    expect("\377\372\030\000ANSI\377\360",10);
    feed("\033[?25l\033[31;44mA\033[91;104mB\033[0mC");
    draw(true);
    for(unsigned col=0;col<3;col++){
        unsigned counts[256]={0};
        for(unsigned i=0;i<16;i++)for(unsigned j=0;j<8;j++)
            counts[raw_pixel(col*8+j,32+i)]++;
        if(!col)assert(counts[1]&&counts[4]&&!counts[0]);
        if(col==1)assert(counts[1]&&counts[4]&&counts[1]+counts[4]==128);
        if(col==2)assert(counts[7]&&counts[0]&&counts[7]+counts[0]==128);
    }
    feed("\033[38;5;196;48;2;0;0;255mD\033[38:2::255:0:0;48:5:21mE");
    assert(console_attrs()[3]==ansi_pack(ansi_rgb(255,0,0),ansi_rgb(0,0,255)));
    assert(console_attrs()[4]==console_attrs()[3]);
    feed("\033[1;3;4;9mF\033[22;23;24;29mG");
    assert(console_attrs()[5]==(console_attrs()[3]|BOLD|ITALIC|ATTR_UNDERLINE|STRIKE));
    assert(console_attrs()[6]==console_attrs()[3]);
    feed("\033[?1049hALT\033[?1049h\033[?1049lH");
    row(0,"ABCDEFGH");assert(console_attrs()[7]==console_attrs()[3]);
    feed("\033[0m\033[2;1H\333\334\335\336\337\304\263");
    draw(true);
    for(unsigned i=0;i<16;i++)for(unsigned j=0;j<8;j++){
        assert(pixel(j,48+i)==7);
        assert(pixel(8+j,48+i)==(i>=8?7:0));
        assert(pixel(16+j,48+i)==(j<4?7:0));
        assert(pixel(24+j,48+i)==(j>=4?7:0));
        assert(pixel(32+j,48+i)==(i<8?7:0));
        assert(pixel(40+j,48+i)==(i==7||i==8?7:0));
        assert(pixel(48+j,48+i)==(j==3||j==4?7:0));
    }
    feed("\033[3;1Ha\033[3b\033[2I\033[ZX");row(2,"aaaa    X");
    feed("\033[25;80H\033[101m \033[0m");draw(true);
    assert(pixel(639,431)==1);
    for(unsigned v=0;v<256;v++){
        char seq[48];snprintf(seq,sizeof seq,"\033[1;1H\033[48;5;%um ",v);feed(seq);draw(true);
        if(v==0||v==16)assert(pixel(0,32)==0);
        if(v==15||v==231)assert(pixel(0,32)==7);
    }
    feed("\033[0m\033[2J\033[H\033[38;2;999;0;0mA\033[48;5;300mB");
    assert(console_attrs()[0]==7&&console_attrs()[1]==7);
    feed("\033[38;2;1;2mX");row(0,"ABX");
    for(unsigned n=0;n<256;n++){
        char seq[64];
        snprintf(seq,sizeof seq,"\033[H\033[48;2;%u;%u;%um ",(n&7)*255/7,(n>>3&7)*255/7,(n>>6)*85);
        feed(seq);draw(true);
        for(unsigned k=0;k<8;k++)assert(raw_pixel(k,32)==((n&4?1:0)|(n&32?2:0)|(n&128?4:0)));
    }
    init_frame(30);
    const unsigned bars[]={7,3,6,2,5,1,4,0};
    for(unsigned n=0;n<640;n++)assert(raw_pixel(n,180)==bars[n/80]);
    for(unsigned y=0;y<480;y++)for(unsigned x=0;x<80;x++)
        assert((pixels[y][x]>>30)==(x==79?3u:2u));
    puts("PASS 256 input codes reduced to RGB111, palette, ANSI Telnet and alternate screen");
}
int main(void){
    ansi_test();
    console_size80(false);
    feed("\033[1;1HHEADER\033[2;1HAAA\033[3;1HBBB\033[4;1HCCC\033[5;1HFOOT"
         "\033[2;4r\033[?6h\033[3;1H\n");
    row(0,"HEADER");row(1,"BBB");row(2,"CCC");row(3,"   ");row(4,"FOOT");
    assert(cursor()==240);
    feed("\033[1;1H\033M");row(1,"   ");row(2,"BBB");row(3,"CCC");
    feed("\033[2;1H\033[L");row(2,"   ");row(3,"BBB");
    feed("\033[M");row(2,"BBB");row(3,"   ");
    feed("\033[2;3H\033[6n");expect("\033[2;3R",6);
    feed("\033[?6l\033[r\033[1;1Habcdef\033[1;3H\033[2@");
    row(0,"ab  cdef");
    feed("\033[2P");row(0,"abcdef");
    feed("\033[4hZ\033[4l");row(0,"abZcdef");
    feed("\033[2X");row(0,"abZ  ef");
    feed("\033[10;80Hq\033[31mR");assert(ch(9,79)=='q'-32&&ch(10,0)=='R'-32);
    assert(console_attrs()[800]==1);
    feed("\033[?7l\033[12;80HXY");assert(ch(11,79)=='Y'-32);
    feed("\033[?7h\033[0m\033[4;3H\0337\033[10;10H\0338");
    assert(cursor()==242);
    feed("\033[1;1H\t");assert(cursor()==8);
    feed("\033[3g\033[1;5H\033H\033[1;1H\t");assert(cursor()==4);
    feed("\033[g\033[1;1H\t");assert(cursor()==79);
    feed("\033[5n\033[c\033Z");expect("\033[0n\033[?6c\033[?6c",14);
    console_feed(255);console_feed(253);console_feed(31);
    expect("\377\373\037\377\372\037\000\120\000\031\377\360",12);
    console_feed(255);console_feed(250);console_feed(24);console_feed(1);console_feed(255);console_feed(240);
    expect("\377\372\030\000VT102\377\360",11);
    console_size80(true);
    console_feed(255);console_feed(253);console_feed(31);
    expect("\377\373\037\377\372\037\000\120\000\036\377\360",12);
    console_key(28);expect("\033[A",3);
    feed("\033[?1h");console_key(29);expect("\033OB",3);
    feed("\033[?1l");console_key(30);expect("\033[D",3);
    console_key(155);expect("\r\n",2);
    feed("\033[20h");console_key(155);expect("\r\n",2);
    feed("\033[20l");console_key(155);expect("\r\0",2);
    feed("\033c\033[?25l");assert(cursor()==2400);
    init_frame(23);
    feed("\033(0lqk\r\nx x\r\nmqj\033(B");
    assert(ch(0,0)==95+'l'-'_'&&ch(0,1)==95+'q'-'_');
    draw(true);
    for(unsigned x=4;x<20;x++)assert(pixel(x,7)==7);
    assert(pixel(3,20)==7&&pixel(19,20)==7);
    assert(pixel(0,0)==0&&pixel(4,0)==0);
    feed("\033[4;1H\033[4;5;31mA\033[0m\033)0\016q\017B");
    assert(console_attrs()[240]==(1|ATTR_UNDERLINE|ATTR_BLINK));
    assert(ch(3,1)==95+'q'-'_'&&ch(3,2)=='B'-32);
    draw(true);assert(pixel(0,62)==1);
    draw(false);assert(pixel(0,62)==0);
    feed("\033[?5h");draw(false);assert(pixel(0,0)==7);
    feed("\033[?5l");draw(true);assert(pixel(0,0)==0);
    feed("\033[30;1H\033]ignored\007A\033Pignored\033\\B\033[12\030C\033%GD");
    row(29,"ABCD");
    feed("\033[9999999999;9999999999H");assert(cursor()==2400); // hidden
    feed("\033[?25h");assert(cursor()==2399);
    feed("\033#8");assert(ch(29,79)=='E'-32&&cursor()==0);
    // Keep renderer bounds exercised with arbitrary hostile and fragmented input.
    uint32_t seed=0x726;
    for(unsigned i=0;i<50000;i++){
        seed=seed*1664525u+1013904223u;console_raw(seed>>24);
        if(i%1000==0)draw(i&1);
    }
    console_start(true);feed("\033[25;1Hfoo\r\n");assert(console_scrolls()==1);
    uint8_t dest[40];for(unsigned i=0;i<100&&console_batch(dest,false)!=255;i++){}
    console_start(false);feed("hello");assert(console_row(dest)==0);
    assert(dest[0]=='h'-32+32); // native 40-column lowercase
    // Confirm the dual-screen player remains in the combined renderer.
    assert(vg_control(250,86));assert(vg_control(251,0));
    puts("PASS VT102 parser, margins, queries, keys, line graphics, effects, fuzz and player integration");
    return 0;
}
