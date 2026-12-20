// Exercise the exact SIO handler without Pico headers.
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <assert.h>
#include <stdio.h>
#define PORT 0
#define CMD_PIN 2
static uint64_t now;
static uint8_t rx[85],tx[128];
static unsigned nr,nt,pos,starts,stops,draws;
static bool resource=true,bus=true,draw_ok=true;
static uint64_t time_us_64(void){return now;}
static void sleep_us(unsigned n){now+=n;}
static void tight_loop_contents(void){now++;}
static bool gpio_get(int n){(void)n;return bus;}
static bool uart_is_readable(int n){(void)n;return pos<nr;}
static struct {uint32_t dr,rsr;} uart_hw;
#define uart_get_hw(port) (uart_hw.dr=rx[pos++],&uart_hw)
static uint8_t checksum(const uint8_t *p,unsigned n){
    unsigned sum=0;while(n--){sum+=*p++;sum=(sum&255)+(sum>>8);}return (uint8_t)sum;
}
static void send_byte(uint8_t b){assert(nt<sizeof tx);tx[nt++]=b;}
static void send_bytes(const uint8_t *p,unsigned n){while(n--)send_byte(*p++);}
static bool vga_start(unsigned mode){assert(mode==31);starts++;return resource;}
static void vga_stop(void){stops++;}
static bool vga_gfx_draw(unsigned op,const uint8_t p[84]){
    assert(op==7&&p[2]==8);draws++;return draw_ok;
}
#include "../../firmware/wifi/gfx_service.h"
static void control(unsigned op,bool allowed){
    nt=0;gfx_command(0x74,op,0,allowed);
}
static void write_row(bool allowed){
    nt=pos=0;gfx_command(0x75,7,0,allowed);
}
int main(void){
    control(0,false);assert(nt==15&&tx[0]==0x41&&tx[1]==0x43&&!memcmp(tx+2,"GFX1\1",5)&&tx[7]==0);
    control(1,false);assert(nt==1&&tx[0]==0x4e&&!starts);
    resource=false;control(1,true);assert(nt==2&&tx[1]==0x45&&!gfx_active);
    resource=true;control(1,true);assert(gfx_active&&starts==2&&tx[7]==1&&gfx_deadline==now-1000+120000000ull);
    control(1,true);assert(starts==2&&gfx_active);
    memset(rx,0,sizeof rx);rx[2]=8;rx[84]=checksum(rx,84);nr=85;
    write_row(false);assert(nt==1&&tx[0]==0x4e&&!draws);
    write_row(true);assert(nt==3&&tx[0]==0x41&&tx[1]==0x41&&tx[2]==0x43&&draws==1);
    write_row(true);assert(draws==2); // absolute draw may be safely retried
    rx[84]^=1;write_row(true);assert(nt==2&&tx[1]==0x4e&&draws==2);
    nr=4;write_row(true);assert(nt==2&&tx[1]==0x4e&&draws==2);
    nr=85;rx[84]^=1;draw_ok=false;write_row(true);assert(nt==3&&tx[2]==0x45&&draws==3);
    control(2,false);assert(!gfx_active&&stops==1&&tx[7]==0);
    control(2,false);assert(stops==1);
    write_row(true);assert(tx[0]==0x4e&&draws==3);
    puts("PASS GFX1 service ownership, idempotent open/close, busy, checksum, timeout and draw errors");
}
