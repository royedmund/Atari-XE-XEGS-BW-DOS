#define HOST_VIDEO
#include "vga.c"
#include "console.h"
#include <assert.h>
#include <stdio.h>
bool vga_start(unsigned cmd){init_frame(cmd);return true;}
void vga_stop(void){}
void telnet_out(const uint8_t *p,unsigned n){(void)p;(void)n;}
static unsigned pixel(unsigned x,unsigned y){
    return (pixels[y][x/10]>>(3*(x%10)))&7;
}
static void feed(const char *s){while(*s)console_raw((uint8_t)*s++);}
static void draw(void){
    unsigned pos;
    const uint8_t *s=console_cells(&pos);
    vga_terminal_effects(console_reverse(),true);
    vga_render(s,console_attrs(),pos,true);
}
static void bitmap(unsigned row,unsigned col,unsigned g,unsigned fg,unsigned bg,bool rev,bool underline){
    for(unsigned y=0;y<16;y++)for(unsigned x=0;x<8;x++){
        unsigned bits=(underline&&y==14?255:font_vt100[g][y])^(rev?255:0);
        assert(pixel(col*8+x,row*16+y)==(((bits>>x)&1)?fg:bg));
    }
}
static void ppm(const char *path){
    FILE *f=fopen(path,"wb");assert(f);
    fprintf(f,"P6\n640 480\n255\n");
    for(unsigned y=0;y<480;y++)for(unsigned x=0;x<640;x++){
        unsigned c=pixel(x,y);
        uint8_t rgb[]={c&1?255:0,c&2?255:0,c&4?255:0};
        assert(fwrite(rgb,1,sizeof rgb,f)==sizeof rgb);
    }
    assert(!fclose(f));
}
int main(int argc,char **argv){
    init_frame(21);
    /* All ordinary glyphs have a gutter and no underline collisions. */
    for(unsigned g=0;g<95;g++){
        unsigned any=0;
        for(unsigned y=0;y<16;y++){
            unsigned bits=font_vt100[g][y];any|=bits;
            assert(!(bits&128));
            if(y==0||y>=14)assert(!bits);
        }
        assert((g==0)==(any==0));
    }
    for(const char *p="gjpqy";*p;p++)
        assert(font_vt100[*p-32][12]&&font_vt100[*p-32][13]);
    assert(!font_vt100['P'-32][12]);
    assert(memcmp(font_vt100['0'-32],font_vt100['O'-32],16));
    assert(memcmp(font_vt100['1'-32],font_vt100['l'-32],16));
    assert(memcmp(font_vt100['I'-32],font_vt100['l'-32],16));
    /* Exercise every glyph at several word boundaries, including last column. */
    for(unsigned g=0;g<128;g++)for(unsigned col=0;col<80;col+=7){
        cell(3,col,g,1|(4<<3));bitmap(3,col,g,1,4,false,false);
        cell(3,col,g|128,2|(4<<3)|64);bitmap(3,col,g,2,4,true,true);
    }
    cell(29,79,'Z'-32,7);bitmap(29,79,'Z'-32,7,0,false,false);
    for(unsigned y=480;y<525;y++)for(unsigned i=0;i<64;i++)assert(!pixels[y][i]);
    /* DEC graphics: verify exact joins across both cell axes. */
    for(unsigned i=0;i<80;i++)cell(1,i,95+'q'-'_',7);
    for(unsigned x=0;x<640;x++)assert(pixel(x,23)==7&&pixel(x,24)==7);
    for(unsigned i=0;i<30;i++)cell(i,20,95+'x'-'_',7);
    for(unsigned y=0;y<480;y++)assert(pixel(163,y)==7&&pixel(164,y)==7);
    memset(pixels,0,sizeof pixels);
    banner(0,"Aa0g","VT100");
    for(unsigned i=0;i<4;i++)for(unsigned y=0;y<16;y++)for(unsigned x=0;x<8;x++){
        unsigned c=((font_vt100["Aa0g"[i]-32][y]>>x)&1)?7:0;
        assert(pixel(16+i*16+x*2,y)==c&&pixel(17+i*16+x*2,y)==c);
    }
    /* TERM80 and VGAPLAY must use the same bitmap as direct cell rendering. */
    console_size80(false);init_frame(21);
    feed("\033[?25l\033[32mQgy\033[4mP\033[0m\033(0q\033(B");
    draw();
    bitmap(2,0,'Q'-32,2,0,false,false);
    bitmap(2,1,'g'-32,2,0,false,false);
    bitmap(2,2,'y'-32,2,0,false,false);
    bitmap(2,3,'P'-32,2,0,false,true);
    bitmap(2,4,95+'q'-'_',7,0,false,false);
    for(unsigned mode=22;mode<=24;mode++){
        console_size80(mode>=23);init_frame(mode);
        feed("\033[?25l\033[36mQgy");
        draw();
        bitmap(mode>=23?0:2,0,'Q'-32,6,0,false,false);
        bitmap(mode>=23?0:2,1,'g'-32,6,0,false,false);
    }
    assert(vg_control(250,86));
    text_v(5,3,3,6,"Qgy");
    bitmap(5,3,'Q'-32,6,0,false,false);
    bitmap(5,4,'g'-32,6,0,false,false);
    bitmap(5,5,'y'-32,6,0,false,false);
    assert(vg_control(251,0));

    if(argc==3){
        console_size80(false);init_frame(21);
        feed("\033[?25l\033[32mroy@raspberrypi:~$ \033[37mls -l\r\n"
             "total 24\r\n"
             "drwxr-xr-x  2 roy roy 4096 Dec 20 12:10 \033[36mMIDI\033[37m\r\n"
             "-rw-r--r--  1 roy roy  248 Dec 20 12:10 README.txt\r\n"
             "-rw-r--r--  1 roy roy  512 Dec 20 12:10 WIFI.CFG\r\n\r\n"
             "\033[32mABCDEFGHIJKLMNOPQRSTUVWXYZ  0123456789\r\n"
             "abcdefghijklmnopqrstuvwxyz  g j p q y  0O 1Il\r\n"
             "\\ ! \" # $ % & ' ( ) * + , - . / : ; < = > ? @ [ ] ^ _ ` { | } ~\r\n\r\n"
             "\033[36m\033(0lqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqk\r\n"
             "x\033(B DEC SPECIAL GRAPHICS             \033(0x\r\n"
             "tqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqu\r\n"
             "x\033(B \033(0`abcdefghi\033(B   \033(0opqrsxyz{|}~\033(B        \033(0x\r\n"
             "mqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqj\033(B\033[0m\r\n\r\n"
             "\033[4mUNDERLINE\033[0m   \033[7mREVERSE VIDEO\033[0m   \033[31mRED\033[0m   \033[33mYELLOW\033[0m\r\n\r\n"
             "\033[32mroy@raspberrypi:~$ ");
        draw();ppm(argv[1]);
        assert(vg_control(250,86));
        uint8_t r[40]={0};r[5]=5;vg_directory(2,0,r);
        const char *names[]={"ACMSDEMO.MID","AFTRGLOW.MID","BOHEMFX.MID","MIDITEST.MID","PIANODEMO.MID"};
        for(unsigned i=0;i<5;i++){snprintf((char *)r+8,32,"%s",names[i]);vg_directory(2,i+1,r);}
        assert(vg_control(252,1));assert(vg_control(253,4));assert(vg_control(254,6));assert(vg_control(255,2));
        memcpy(r+4,"01:2202:44",10);r[14]=10;vg_time(r);
        ppm(argv[2]);assert(vg_control(251,0));
    }
    puts("PASS shared 128-glyph font, descenders, pixel packing, DEC joins, banner, terminal and player");
}
