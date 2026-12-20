#include "../../firmware/music_clip.h"
#include <assert.h>
#include <stdio.h>
#define PORT 0
#define CMD_PIN 2
enum { USB_WAIT,USB_READY,USB_PLAYING,USB_DONE,USB_ERROR };
static music_clip mus_clip;
static bool mus_owner;
static uint64_t now,midi_deadline;
static uint8_t rx[129],tx[64];
static unsigned rxlen,nt,pos,starts,usb=USB_READY,notes;
static bool bus=true,resource=true;
static uint64_t time_us_64(void){return now;}
static void sleep_us(unsigned n){now+=n;}
static bool send(uint8_t cin,uint8_t status,uint8_t a,uint8_t b,bool verbose){
    (void)cin;(void)status;(void)a;(void)b;(void)verbose;notes++;return true;
}
static void sleep_ms(unsigned n){now+=(uint64_t)n*1000;mc_tick(&mus_clip,(uint32_t)(now/1000),send);}
static void tight_loop_contents(void){now++;}
static bool gpio_get(int n){(void)n;return bus;}
static bool uart_is_readable(int n){(void)n;return pos<rxlen;}
static struct {uint32_t dr,rsr;} uart_hw;
#define uart_get_hw(port) (uart_hw.dr=rx[pos++],&uart_hw)
static uint8_t checksum(const uint8_t *p,unsigned n){
    unsigned sum=0;while(n--){sum+=*p++;sum=(sum&255)+(sum>>8);}return (uint8_t)sum;
}
static void send_byte(uint8_t b){assert(nt<sizeof tx);tx[nt++]=b;}
static void send_bytes(const uint8_t *p,unsigned n){while(n--)send_byte(*p++);}
static bool midi_start(void){starts++;return resource;}
static unsigned usb_status(void){return usb;}
#include "../../firmware/wifi/music_service.h"
static void control(unsigned op,unsigned arg,bool allowed){nt=0;mus_command(0x76,op,arg,allowed);}
static void upload(bool allowed){nt=pos=0;mus_command(0x77,0,0,allowed);}
int main(void){
    control(0,0,false);assert(nt==19&&!memcmp(tx+2,"MUS1\1",5)&&!tx[7]);
    control(1,0,false);assert(tx[0]==0x4e&&!starts);
    resource=false;control(1,0,true);assert(tx[1]==0x45&&!mus_owner);
    resource=true;control(1,0,true);assert(mus_owner&&starts==2&&tx[7]==1);
    control(1,0,true);assert(starts==2);
    memset(rx,0,sizeof rx);rx[0]=1;rx[2]=100;rx[4]=9;rx[10]=0x91;rx[11]=60;rx[12]=96;
    rx[128]=checksum(rx,128);rxlen=129;
    upload(false);assert(tx[0]==0x4e);
    rx[128]^=1;upload(true);assert(tx[1]==0x4e&&!mus_clip.count);rx[128]^=1;
    rxlen=64;upload(true);assert(tx[1]==0x4e&&!mus_clip.count);rxlen=129;
    upload(true);assert(nt==3&&tx[2]==0x43&&mus_clip.count==1&&mus_clip.gen==9);
    usb=USB_WAIT;control(2,9,true);assert(tx[1]==0x45);
    usb=USB_READY;control(2,8,true);assert(tx[1]==0x45);
    control(2,9,true);assert(tx[1]==0x43&&mc_busy(&mus_clip));
    upload(true);assert(tx[0]==0x4e);
    mc_tick(&mus_clip,(uint32_t)(now/1000),send);assert(notes==1);
    assert(!mus_release()); // competing foreground operation asks for stop
    control(4,0,true);assert(tx[1]==0x43&&!mus_owner&&notes==2);
    control(4,0,false);assert(tx[1]==0x43&&!mus_owner);
    control(1,0,true);assert(mus_owner);assert(now<mus_deadline);
    assert(mus_release()&&!mus_owner);
    puts("PASS MUS1 SIO ownership, USB readiness, checksum, timeout, stop/close, busy and retries");
}
