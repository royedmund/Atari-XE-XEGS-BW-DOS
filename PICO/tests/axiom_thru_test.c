#include <assert.h>
#include <stdio.h>
#include "../firmware/axiom_thru.h"
static unsigned count,fail;
static uint8_t logbuf[128][4];
static bool send(uint8_t c,uint8_t s,uint8_t a,uint8_t b,bool verbose){
    (void)verbose;assert(count<128);logbuf[count][0]=c;logbuf[count][1]=s;logbuf[count][2]=a;logbuf[count][3]=b;return ++count!=fail;
}
int main(void){
    axiom_live a={0};assert(axiom_start(&a,send)&&count==6&&a.touched==1);
    const uint8_t packets[][4]={{9,0x90,60,100},{8,0x80,60,0},{9,0x90,60,0},{9,0x99,36,100},{11,0xb0,7,90},{11,0xb0,64,127},{14,0xe0,0,64},{13,0xd0,70,127},{12,0xc0,40,127},{10,0xa9,36,80}};
    for(unsigned i=0;i<sizeof packets/sizeof packets[0];i++)assert(axiom_packet(&a,send,packets[i]));
    assert(count==16&&a.touched==0x201&&logbuf[9][1]==0x99&&logbuf[13][3]==0&&logbuf[14][3]==0);
    uint8_t bad[]={9,0x90,128,0},other[]={4,0xf0,1,2},head[]={4,0xf0,0x7f,0x7f},stop[]={7,6,1,0xf7},play[]={7,6,2,0xf7},clock[]={15,0xf8,0,0};
    assert(axiom_packet(&a,send,bad)&&axiom_packet(&a,send,other)&&axiom_packet(&a,send,stop)&&count==16);
    assert(axiom_packet(&a,send,head)&&axiom_packet(&a,send,play)&&a.last_mmc==2&&count==16);
    assert(axiom_packet(&a,send,head)&&axiom_packet(&a,send,clock)&&axiom_packet(&a,send,stop));
    assert(a.last_mmc==1&&count==24&&!a.touched&&logbuf[23][1]==0xb9&&logbuf[23][2]==120);
    assert(axiom_packet(&a,send,packets[3]));fail=count+1;assert(!axiom_panic(&a,send)&&count==29);
    fail=count+1;assert(!axiom_packet(&a,send,packets[0])&&a.touched==1);
    puts("PASS GM channel voice, drum channel, zero velocity, padding, MMC filtering/STOP, multi-channel panic and failure");
}
