// Included once by wifi.c, core 0. No filesystem operations after baseline.
#include <stdio.h>
#include <string.h>
#include "hardware/dma.h"
#include "hardware/spi.h"
#include "diskio.h"
extern uint8_t sd716_r1,sd716_token,sd716_select;
extern LBA_t sd716_lba;
extern bool sd716_valid;
extern uint8_t sd716_ref[512];
enum {PRE,INIT,STA,ONLINE,END,SLOW,NSTAGE};
typedef struct { unsigned hz; uint16_t dma; uint8_t flags,rc,r1,token; } Sample716;
static Sample716 samples716[NSTAGE];
static uint8_t scratch716[512];
static uint8_t first716;
static void reset716(void){
    memset(samples716,0xff,sizeof samples716);
    first716=NSTAGE;
}
static uint8_t sample716(unsigned n){
    Sample716 *p=&samples716[n];
    if(!sd716_valid||pc_files_busy())return 255;
    p->dma=0;
    for(unsigned i=0;i<NUM_DMA_CHANNELS;i++)
        if(dma_channel_is_claimed(i))p->dma|=(uint16_t)(1u<<i);
    p->flags=0;
    for(unsigned i=0;i<4;i++)
        if(gpio_get_function(16+i)!=(i==1?GPIO_FUNC_SIO:GPIO_FUNC_SPI))p->flags|=1u<<i;
    if(!gpio_get(17))p->flags|=16;
    if(!(spi_get_hw(spi0)->cr1 & SPI_SSPCR1_SSE_BITS))p->flags|=32;
    if(spi_is_busy(spi0))p->flags|=64;
    if(!spi_get_hw(spi0)->cpsr)p->flags|=128;
    p->hz=0;
    if(p->flags)p->rc=0xe0;
    else{
        unsigned old=spi_get_baudrate(spi0);
        p->hz=n==SLOW?spi_set_baudrate(spi0,400000):old;
        sd716_r1=sd716_token=255;sd716_select=0;
        DRESULT result=disk_read(0,scratch716,sd716_lba,1);
        p->r1=sd716_r1;p->token=sd716_token;
        if(n==SLOW)spi_set_baudrate(spi0,old);
        p->rc=result==RES_OK?(memcmp(scratch716,sd716_ref,512)?0xe1:0):
              sd716_select?0xe2:0x80u|(unsigned)result;
    }
    if(p->rc&&first716==NSTAGE)first716=n;
    return p->rc;
}
static bool report716(unsigned arg,uint8_t *out){
    static const char *names[]={"PRE","INIT","STA","LINK","END","SLOW"};
    char s[40];
    if(arg==20){
        if(first716<NSTAGE){
            Sample716 *p=&samples716[first716];
            snprintf(s,sizeof s,"FIRST %s R1 %02X TOKEN %02X",names[first716],p->r1,p->token);
        }else snprintf(s,sizeof s,"NO RAW FAILURE RECORDED");
    }else{
        unsigned i=arg-14;
        if(i>=NSTAGE)return false;
        Sample716 *p=&samples716[i];
        if(p->rc==255)snprintf(s,sizeof s,"%-5s --",names[i]);
        else snprintf(s,sizeof s,"%-5s %02X   %04u    %02X    %04X",names[i],p->rc,p->hz/1000,p->flags,p->dma);
    }
    memset(out,0,48);memcpy(out,"WF1",3);out[5]=16;out[6]=arg;out[7]=16;
    for(unsigned i=0;s[i]&&i<38;i++)out[i+8]=s[i]-32;
    return true;
}
