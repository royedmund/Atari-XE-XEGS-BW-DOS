/* Core 0 only. FAT32 /TRANSFER, binary bytes, no overwrites.
 * Separate from ATR filesystem: Atari CIO owns the disk file.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include "pico/stdlib.h"
#include "hardware/uart.h"
#include "hardware/structs/uart.h"
#include "ff.h"
#include "sio_xfer.h"
#include "xfer_name.h"
#include "transfer_dir.h"
#define TMP "0:/TRANSFER/XFERPART.TMP"
#define ACK 0x41
#define NAK 0x4e
#define COMPLETE 0x43
#define ERROR 0x45
enum { NONE,IMPORT,EXPORT };
static FIL file;
static unsigned mode;
static char path[32];
static uint32_t next_block;
static uint8_t previous[130];
static bool short_block,committed,poison;
bool sio_xfer_active(void){return mode!=NONE;}
static uint8_t sum(const uint8_t *p,unsigned n){
    unsigned s=0;while(n--){s+=*p++;s=(s&255u)+(s>>8);}return (uint8_t)s;
}
static void tx(const uint8_t *p,unsigned n){uart_write_blocking(uart0,p,n);uart_tx_wait_blocking(uart0);}
static void byte(uint8_t b){tx(&b,1);}
static void complete(bool ok){sleep_us(1000);byte(ok?COMPLETE:ERROR);}
static void reply(const uint8_t *p,unsigned n){complete(true);sleep_us(1000);tx(p,n);byte(sum(p,n));}
static bool receive(uint8_t *p,unsigned n){
    uint64_t end=time_us_64()+250000;
    for(unsigned i=0;i<=n;i++){
        while(!uart_is_readable(uart0)){
            if(!gpio_get(2)||time_us_64()>=end)return false;
            tight_loop_contents();
        }
        if(!gpio_get(2)||time_us_64()>=end)return false;
        uint32_t v=uart_get_hw(uart0)->dr;
        if(v&0xf00u){uart_get_hw(uart0)->rsr=0;return false;}
        if(i==n)return (uint8_t)v==sum(p,n);
        p[i]=(uint8_t)v;
    }
    return false;
}
static bool begin(unsigned op,const uint8_t raw[13]){
    char name[13],dest[32]="0:/TRANSFER/";FILINFO info;
    if(!xfer_name(raw,name))return false;
    strcat(dest,name);
    if(mode!=NONE)return mode==op&&!poison&&!strcmp(dest,path);
    committed=false;
    if(op==IMPORT){
        if(f_open(&file,dest,FA_READ)!=FR_OK)return false;
        if(f_size(&file)>8388480u){f_close(&file);return false;}
    }else{
        if(f_stat(dest,&info)!=FR_NO_FILE)return false;
        /* Never truncate a stale staging file; operator can recover it. */
        if(f_open(&file,TMP,FA_WRITE|FA_CREATE_NEW)!=FR_OK)return false;
    }
    strcpy(path,dest);mode=op;next_block=0;short_block=false;poison=false;return true;
}
static bool finish(bool commit){
    if(mode==NONE)return !commit||committed;
    unsigned old=mode;
    bool ok=true;
    if(old==EXPORT && commit && (poison||f_sync(&file)!=FR_OK))ok=false;
    if(f_close(&file)!=FR_OK){poison=true;return false;}
    mode=NONE;committed=false;
    if(old==EXPORT){
        if(!commit)return f_unlink(TMP)==FR_OK;
        if(!ok)return false;
        /* FatFs rename refuses an existing destination. */
        if(f_rename(TMP,path)!=FR_OK)return false;
    }
    committed=commit&&ok;return ok;
}
static bool write_block(uint16_t block,const uint8_t p[130]){
    if(mode!=EXPORT||poison||p[1]||!p[0]||p[0]>128)return false;
    if(next_block && (uint32_t)block==next_block-1)return !memcmp(previous,p,130);
    if((uint32_t)block!=next_block || short_block || block==65535)return false;
    UINT n=0;
    if(f_write(&file,p+2,p[0],&n)!=FR_OK||n!=p[0]){
        poison=true;return false;
    }
    memcpy(previous,p,130);next_block++;short_block=p[0]<128;return true;
}
void sio_xfer_command(uint8_t cmd,uint16_t aux){
    uint8_t p[130]={0};
    if(cmd==0x67 && mode==NONE){
        char name[13];uint32_t len=0;
        p[0]=(uint8_t)transfer_entry(aux,name,&len);
        if(!p[0]){memcpy(p+1,name,13);for(unsigned i=0;i<4;i++)p[14+i]=(uint8_t)(len>>(8*i));}
        byte(ACK);reply(p,18);return;
    }
    if(cmd==0x60 && !aux){
        const uint8_t id[8]={'X','F','E','R',1,128,(uint8_t)mode,0};
        byte(ACK);reply(id,8);return;
    }
    if(cmd==0x62 && mode==IMPORT){
        UINT n=0;FSIZE_t pos=(FSIZE_t)aux*128u;
        byte(ACK);
        if(pos<f_size(&file) && (f_lseek(&file,pos)!=FR_OK || f_read(&file,p+2,128,&n)!=FR_OK)){
            complete(false);return;
        }
        p[0]=(uint8_t)n;reply(p,sizeof p);return;
    }
    if(cmd==0x65 && aux<=1){
        const uint8_t ok[8]={'X','F','E','R',1,128,0,0};
        byte(ACK);if(finish(aux==1))reply(ok,8);else complete(false);return;
    }
    if(((cmd==0x61||cmd==0x63)&&!aux)||cmd==0x64){
        unsigned n=cmd==0x64?130:13;
        byte(ACK);
        if(!receive(p,n)){sleep_us(1000);if(gpio_get(2))byte(NAK);return;}
        sleep_us(1000);byte(ACK);
        bool ok=cmd==0x64?write_block(aux,p):begin(cmd==0x61?IMPORT:EXPORT,p);
        complete(ok);return;
    }
    byte(NAK);
}
