#include <assert.h>
#include <stdio.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#define NUM_DMA_CHANNELS 16
#define GPIO_FUNC_SPI 1
#define GPIO_FUNC_SIO 2
#define SPI_SSPCR1_SSE_BITS 2
#define RES_OK 0
typedef unsigned LBA_t,DRESULT;
static struct {unsigned cr1,cpsr;} hw={2,4};
#define spi0 0
#define spi_get_hw(n) (&hw)
static unsigned freq=1973684,reads;
static bool fault,busy,cs=true,wrong;
static unsigned spi_get_baudrate(int unused){(void)unused;return freq;}
static unsigned spi_set_baudrate(int unused,unsigned f){(void)unused;return freq=f;}
static bool spi_is_busy(int n){return n!=0;}
static bool gpio_get(int pin){assert(pin==17);return cs;}
static unsigned gpio_get_function(int pin){return pin==17?2:1;}
static bool dma_channel_is_claimed(unsigned n){return n==15||n==1;}
static bool pc_files_busy(void){return busy;}
uint8_t sd716_ref[512],sd716_r1,sd716_token,sd716_select;
LBA_t sd716_lba=77;
bool sd716_valid;
static DRESULT disk_read(int drv,uint8_t *p,LBA_t lba,int count){
    assert(!drv&&lba==77&&count==1);reads++;
    sd716_r1=0;
    if(fault&&freq>400000)return 1;
    sd716_token=254;memcpy(p,sd716_ref,512);p[511]^=wrong;return 0;
}
#include "../../firmware/wifi/probe716.h"
int main(void){
    uint8_t out[48];
    reset716();assert(sample716(PRE)==255&&!reads);
    sd716_valid=true;busy=true;assert(sample716(PRE)==255&&!reads);
    busy=false;assert(!sample716(PRE)&&samples716[PRE].dma==0x8002);
    assert(!sample716(INIT));assert(!sample716(STA));fault=true;
    assert(sample716(ONLINE)==0x81&&first716==ONLINE);
    assert(sample716(END)==0x81&&first716==ONLINE);
    assert(!sample716(SLOW)&&freq==1973684);
    for(unsigned n=14;n<=20;n++){
        assert(report716(n,out)&&out[6]==n&&out[7]==16);
        for(int j=8;j<46;j++)putchar(out[j]+32);
        puts("");
    }
    assert(!report716(21,out));reset716();cs=false;
    assert(sample716(PRE)==0xe0&&reads==6);
    cs=true;fault=false;wrong=true;assert(sample716(END)==0xe1);
}
