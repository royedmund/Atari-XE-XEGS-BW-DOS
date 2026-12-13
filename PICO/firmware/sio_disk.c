/* Single-density ATR emulator, optional D1-D4. Only core 0 owns FatFs. */
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#include "pico/stdlib.h"
#include "hardware/uart.h"
#include "hardware/structs/uart.h"
#include "ff.h"
#include "tf_card.h"
#include "atr.h"
#include "sio_disk.h"
#define ACK 0x41
#define NAK 0x4e
#define COMPLETE 0x43
#define ERROR 0x45
static FATFS fs;
typedef struct {
    FIL image;
    atr_geometry geom;
    bool mounted,writable;
    uint8_t flags;
} disk_unit;
#if defined(ATARI_FOUR_DRIVES) && ATARI_FOUR_DRIVES
#define DRIVE_COUNT 4u
#else
#define DRIVE_COUNT 1u
#endif
static disk_unit drives[DRIVE_COUNT];
static const char *const paths[4]={"0:/BOOT.ATR","0:/DEV.ATR","0:/MUSIC.ATR","0:/WORK.ATR"};
static disk_unit *get_unit(unsigned unit){
    return unit>=1 && unit<=DRIVE_COUNT ? &drives[unit-1] : NULL;
}
static uint8_t sum(const uint8_t *p, unsigned n) {
    unsigned s=0;
    while(n--) { s+=*p++; s=(s&255u)+(s>>8); }
    return (uint8_t)s;
}
static void tx(const uint8_t *p, unsigned n) {
    uart_write_blocking(uart0,p,n); uart_tx_wait_blocking(uart0);
}
static void byte(uint8_t b) { tx(&b,1); }
static void reply(const uint8_t *p,unsigned n) {
    sleep_us(1000); byte(COMPLETE); sleep_us(1000);
    tx(p,n); byte(sum(p,n));
}
static void error(void) { sleep_us(1000); byte(ERROR); }
bool sio_disk_unit_mounted(unsigned unit){
    disk_unit *d=get_unit(unit);return d && d->mounted;
}
bool sio_disk_mounted(void){return sio_disk_unit_mounted(1);}
static void mount_unit(unsigned unit){
    disk_unit *d=get_unit(unit);const char *path=paths[unit-1];
    uint8_t h[16];UINT n=0;
    if(f_open(&d->image,path,FA_READ)!=FR_OK)return;
    if(f_read(&d->image,h,sizeof h,&n)!=FR_OK || n!=sizeof h ||
       !atr_parse(h,f_size(&d->image),&d->geom) ||
       d->geom.sector_size!=128 || d->geom.sectors!=720){
        f_close(&d->image);return;
    }
    d->mounted=true;
#if ATARI_DISK_WRITE
    if(!(DRIVE_COUNT==4 && unit==1) && !(h[15]&1) && h[8]==0){
        if(f_close(&d->image)!=FR_OK){d->mounted=false;return;}
        if(f_open(&d->image,path,FA_READ|FA_WRITE)==FR_OK)d->writable=true;
        else if(f_open(&d->image,path,FA_READ)!=FR_OK)d->mounted=false;
    }
#endif
}
void sio_disk_mount(void){
    pico_fatfs_spi_config_t cfg={spi0,100000,2000000,16,17,18,19,true};
    if(!pico_fatfs_set_config(&cfg))return;
    if(f_mount(&fs,"0:",1)!=FR_OK)return;
    for(unsigned unit=1;unit<=DRIVE_COUNT;unit++)mount_unit(unit);
}
static bool read_sector(disk_unit *d,FSIZE_t pos,uint8_t *p){
    UINT n=0;
    return f_lseek(&d->image,pos)==FR_OK && f_read(&d->image,p,128,&n)==FR_OK && n==128;
}
static bool receive_data(uint8_t *p) {
    uint64_t end=time_us_64()+250000;
    for(unsigned i=0;i<129;i++) {
        while(!uart_is_readable(uart0)) {
            if(!gpio_get(2)||time_us_64()>=end) return false;
            tight_loop_contents();
        }
        if(!gpio_get(2)||time_us_64()>=end) return false;
        uint32_t d=uart_get_hw(uart0)->dr;
        if(d&0xf00u) { uart_get_hw(uart0)->rsr=0; return false; }
        if(i==128) return (uint8_t)d==sum(p,128);
        p[i]=(uint8_t)d;
    }
    return false;
}
void sio_disk_unit_command(unsigned unit,uint8_t cmd,uint16_t sector){
    disk_unit *d=get_unit(unit);
    if(!d || !d->mounted)return;
    uint8_t data[128], verify[128];
    uint64_t pos; uint16_t len;
    if(cmd==0x53) {
        uint8_t st[4]={(uint8_t)(0x10|d->flags|(d->writable?0:8)),0xff,0xe0,0};
        byte(ACK); reply(st,4); return;
    }
    if(cmd!=0x52 && cmd!=0x50 && cmd!=0x57) { byte(NAK); return; }
    if(!atr_sector(&d->geom,sector,&pos,&len)||len!=128) { byte(NAK); return; }
    byte(ACK);
    if(cmd==0x52) {
        if(!read_sector(d,(FSIZE_t)pos,data)) { d->flags=4; error(); return; }
        d->flags=0; reply(data,128); return;
    }
    /* Receive the full host data frame even for a write-protected disk. */
    if(!receive_data(data)) { d->flags=2; sleep_us(1000); if(gpio_get(2)) byte(NAK); return; }
    sleep_us(1000); byte(ACK);
    if(!d->writable) { d->flags=4; error(); return; }
    UINT n=0;
    if(f_lseek(&d->image,(FSIZE_t)pos)!=FR_OK || f_write(&d->image,data,128,&n)!=FR_OK ||
       n!=128 || f_sync(&d->image)!=FR_OK ||
       (cmd==0x57 && (!read_sector(d,(FSIZE_t)pos,verify)||memcmp(data,verify,128)))) {
        d->flags=4; d->writable=false; error(); return;
    }
    d->flags=0; sleep_us(1000); byte(COMPLETE);
}

void sio_disk_command(uint8_t cmd,uint16_t sector){sio_disk_unit_command(1,cmd,sector);}
