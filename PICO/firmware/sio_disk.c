/* ATR and private PICOHD container. Only core 0 owns FatFs. */
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#include "pico/stdlib.h"
#include "hardware/uart.h"
#include "hardware/structs/uart.h"
#include "ff.h"
#include "tf_card.h"
extern bool sd716_capture,sd716_valid;
uint8_t sd716_ref[512];
#include "atr.h"
#include "sio_disk.h"
#ifdef ATARI_PICOHD
#include "picohd.h"
#endif
#define ACK 0x41
#define NAK 0x4e
#define COMPLETE 0x43
#define ERROR 0x45
static FATFS fs;
typedef struct {
    FIL image;
    FIL *file;
    uint64_t base;
    atr_geometry geom;
    bool mounted,writable;
    uint8_t flags;
} disk_unit;
#if defined(ATARI_PICOHD)
#define DRIVE_COUNT 8u
static FIL hard_image;
#elif defined(ATARI_FOUR_DRIVES) && ATARI_FOUR_DRIVES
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
static void mount_unit(unsigned unit,const char *path){
    disk_unit *d=get_unit(unit);if(!d)return;
    d->file=&d->image;d->base=0;
    uint8_t h[16];UINT n=0;
    if(f_open(&d->image,path,FA_READ)!=FR_OK)return;
    if(f_read(&d->image,h,sizeof h,&n)!=FR_OK || n!=sizeof h ||
       !atr_parse(h,f_size(&d->image),&d->geom)
#ifndef ATARI_PICOHD
       || d->geom.sector_size!=128 || d->geom.sectors!=720
#endif
       ){
        f_close(&d->image);return;
    }
    d->mounted=true;
#if ATARI_DISK_WRITE
    if(unit>=2 && unit<=4 && !(h[15]&1) && h[8]==0){
        if(f_close(&d->image)!=FR_OK){d->mounted=false;return;}
        if(f_open(&d->image,path,FA_READ|FA_WRITE)==FR_OK)d->writable=true;
        else if(f_open(&d->image,path,FA_READ)!=FR_OK)d->mounted=false;
    }
#endif
}
#ifdef ATARI_PICOHD
/* Return 0 only when absent, -1 when present but unreadable/invalid. */
static int mount_hard(void){
    FILINFO info;
    FRESULT rc=f_stat("0:/PICOHD.IMG",&info);
    if(rc==FR_NO_FILE)return 0;
    if(rc!=FR_OK)return -1;
    bool write=false;
#if ATARI_DISK_WRITE
    if(f_open(&hard_image,"0:/PICOHD.IMG",FA_READ|FA_WRITE)==FR_OK)write=true;
    else
#endif
    if(f_open(&hard_image,"0:/PICOHD.IMG",FA_READ)!=FR_OK)return -1;
    uint8_t header[PICOHD_HEADER];UINT n=0;hd_partition p[PICOHD_COUNT];
    atr_geometry g[PICOHD_COUNT];
    if(f_read(&hard_image,header,sizeof header,&n)!=FR_OK||n!=sizeof header||
       !hd_parse(header,f_size(&hard_image),p))goto bad;
    for(unsigned i=0;i<PICOHD_COUNT;i++){
        uint8_t atr[16];
        if(f_lseek(&hard_image,(FSIZE_t)p[i].offset)!=FR_OK||
           f_read(&hard_image,atr,sizeof atr,&n)!=FR_OK||n!=sizeof atr||
           !atr_parse(atr,p[i].length,&g[i])||atr[8]||
           (atr[15]&1)!=(p[i].flags&1))goto bad;
    }
    for(unsigned i=0;i<PICOHD_COUNT;i++){
        drives[i].file=&hard_image;drives[i].base=p[i].offset;
        drives[i].geom=g[i];drives[i].mounted=true;
        drives[i].writable=(i>=1&&i<=3)&&write&&!(p[i].flags&1);
    }
    return 1;
bad:
    f_close(&hard_image);return -1;
}
#endif
static bool hd_boot_recover(void);
void sio_disk_mount(void){
    pico_fatfs_spi_config_t cfg={spi0,100000,2000000,16,17,18,19,true};
    if(!pico_fatfs_set_config(&cfg))return;
    if(f_mount(&fs,"0:",1)!=FR_OK)return;
#ifdef ATARI_PICOHD
    FILINFO info;
    FRESULT mode=f_stat("0:/FLOPPY.CFG",&info);
    if(mode==FR_OK){
        /* Explicit, cold-boot removable profile; legacy root filenames. */
        for(unsigned i=1;i<=4;i++)mount_unit(i,paths[i-1]);
    }else if(mode==FR_NO_FILE){
        int hd=mount_hard();
        if(hd==0)for(unsigned i=1;i<=4;i++)mount_unit(i,paths[i-1]);
        /* Malformed hard image: never silently boot a different D1. */
    }
    mount_unit(8,"0:/DISKS/D8.ATR");
#else
    for(unsigned unit=1;unit<=DRIVE_COUNT;unit++)mount_unit(unit,paths[unit-1]);
#endif
    if(!hd_boot_recover()){
        for(unsigned i=0;i<DRIVE_COUNT;i++){drives[i].mounted=false;drives[i].writable=false;}
    }
}
/* Record seek/read FRESULT separately; retain the latest failure in RAM.
 * Do not remount, clear a sticky FatFs error or write to recover a probe. */
static uint8_t last_read_error;
static uint8_t sector_result(disk_unit *d,FSIZE_t pos,uint8_t *p,uint16_t len){
    UINT n=0;
    FRESULT rc=f_lseek(d->file,pos);
    if(rc!=FR_OK)return (uint8_t)(0x40u|rc);
    rc=f_read(d->file,p,len,&n);
    if(rc!=FR_OK)return (uint8_t)(0x80u|rc);
    return n==len?0:0xfc;
}
static bool read_sector(disk_unit *d,FSIZE_t pos,uint8_t *p,uint16_t len){
    uint8_t rc=sector_result(d,pos,p,len);
    if(rc)last_read_error=rc;
    return rc==0;
}
uint8_t sio_disk_last_read_error(void){return last_read_error;}
uint8_t sio_disk_probe_d1(void){
    disk_unit *d=get_unit(1);uint64_t pos,end;uint16_t len;
    sd716_valid=false;
    if(!d||!d->mounted||!atr_sector(&d->geom,1,&pos,&len))return 0xfd;
    uint64_t block=(d->base+pos+511u)&~UINT64_C(511);
    /* A full aligned FAT sector forces a real media read rather than
     * re-reading the cached 128-byte Atari boot sector. Stay inside D1. */
    if(!atr_sector(&d->geom,8,&end,&len)||block+sizeof sd716_ref>d->base+end+len)return 0xfd;
    sd716_capture=true;
    uint8_t rc=sector_result(d,(FSIZE_t)block,sd716_ref,sizeof sd716_ref);
    sd716_capture=false;
    if(rc)sd716_valid=false;
    else if(!sd716_valid)rc=0xfb;
    if(rc)last_read_error=rc;
    return rc;
}
bool sio_disk_geometry(unsigned unit,uint32_t *sectors,uint16_t *sector_size){
    disk_unit *d=get_unit(unit);
    if(!d||!d->mounted)return false;
    *sectors=d->geom.sectors;*sector_size=d->geom.sector_size;return true;
}
bool sio_disk_read_pc(unsigned unit,uint32_t sector,uint8_t data[256],uint16_t *length){
    disk_unit *d=get_unit(unit);uint64_t pos;
    if(!d||!d->mounted||!atr_sector(&d->geom,sector,&pos,length))return false;
    return read_sector(d,(FSIZE_t)(d->base+pos),data,*length);
}
#include "hd_transaction.h"
static bool receive_data(uint8_t *p,uint16_t len) {
    uint64_t end=time_us_64()+250000;
    for(unsigned i=0;i<=len;i++) {
        while(!uart_is_readable(uart0)) {
            if(!gpio_get(2)||time_us_64()>=end) return false;
            tight_loop_contents();
        }
        if(!gpio_get(2)||time_us_64()>=end) return false;
        uint32_t d=uart_get_hw(uart0)->dr;
        if(d&0xf00u) { uart_get_hw(uart0)->rsr=0; return false; }
        if(i==len) return (uint8_t)d==sum(p,len);
        p[i]=(uint8_t)d;
    }
    return false;
}
void sio_disk_unit_command(unsigned unit,uint8_t cmd,uint16_t sector){
    disk_unit *d=get_unit(unit);
    if(!d || !d->mounted)return;
    uint8_t data[256], verify[256];
    uint64_t pos; uint16_t len;
    if(cmd==0x53) {
        uint8_t density=d->geom.sector_size==256?0x20:(d->geom.sectors==1040?0x80:0);
        uint8_t st[4]={(uint8_t)(0x10|density|d->flags|(d->writable?0:8)),0xff,0xe0,0};
        byte(ACK); reply(st,4); return;
    }
#ifdef ATARI_PICOHD
    if(cmd==0x4e) { /* Read-only PERCOM: standard or virtual single-track geometry. */
        uint32_t sectors=d->geom.sectors;unsigned tracks=1,sides=0;
        if(sectors==720||sectors==1040){tracks=40;sectors/=40;}
        else if(sectors==1440&&d->geom.sector_size==256){tracks=40;sides=1;sectors=18;}
        uint8_t percom[12]={(uint8_t)tracks,0,(uint8_t)(sectors>>8),(uint8_t)sectors,
          (uint8_t)sides,(uint8_t)(d->geom.sector_size==256||d->geom.sectors==1040?4:0),
          (uint8_t)(d->geom.sector_size>>8),(uint8_t)d->geom.sector_size,0xff,0,0,0};
        byte(ACK);reply(percom,sizeof percom);return;
    }
#endif
    if(cmd!=0x52 && cmd!=0x50 && cmd!=0x57) { byte(NAK); return; }
    if(!atr_sector(&d->geom,sector,&pos,&len)) { byte(NAK); return; }
    pos+=d->base;
    byte(ACK);
    if(cmd==0x52) {
        if(!read_sector(d,(FSIZE_t)pos,data,len)) { d->flags=4; error(); return; }
        d->flags=0; reply(data,len); return;
    }
    /* Receive the full host data frame even for a write-protected disk. */
    if(!receive_data(data,len)) { d->flags=2; sleep_us(1000); if(gpio_get(2)) byte(NAK); return; }
    sleep_us(1000); byte(ACK);
    if(!d->writable) { d->flags=4; error(); return; }
    UINT n=0;
    if(f_lseek(d->file,(FSIZE_t)pos)!=FR_OK || f_write(d->file,data,len,&n)!=FR_OK ||
       n!=len || f_sync(d->file)!=FR_OK ||
       (cmd==0x57 && (!read_sector(d,(FSIZE_t)pos,verify,len)||memcmp(data,verify,len)))) {
        d->flags=4;
        /* A shared backing-file write error disables writes on every partition. */
        for(unsigned i=0;i<DRIVE_COUNT;i++)if(drives[i].file==d->file)drives[i].writable=false;
        error(); return;
    }
    d->flags=0; sleep_us(1000); byte(COMPLETE);
}

void sio_disk_command(uint8_t cmd,uint16_t sector){sio_disk_unit_command(1,cmd,sector);}
