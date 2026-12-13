/* UART1 PC upload, core 0 only. Stop-and-wait ASCII, no unsolicited logs.
 * SIO is unavailable during the explicit upload maintenance session.
 * Do not run Atari applications during PC transfer. */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include "pico/stdlib.h"
#include "hardware/uart.h"
#include "hardware/structs/uart.h"
#include "ff.h"
#include "pc_serial.h"
#include "xfer_name.h"
#include "fw_update.h"
#include <stdio.h>

#define PC uart1
#define UPDATE_MAX (256u*1024u+48u)
#define STR1(x) #x
#define STR(x) STR1(x)
#define MAX_BYTES 8388480u
#define BLOCK 128u
static FIL file;
static bool active, failed, discard, replace, updating;
static char temp[32], backup[32];
static char line[300], dest[32];
static unsigned used;
static uint32_t size, offset, want_crc, crc;
static uint64_t deadline;
bool pc_serial_active(void){return active;}
static void say(const char *s){uart_puts(PC,s);}
static void touch(void){deadline=time_us_64()+10000000u;}
static uint32_t crc_add(uint32_t v,const uint8_t *p,unsigned n){
    while(n--){v^=*p++;for(unsigned i=0;i<8;i++)v=(v>>1)^((v&1)?0xedb88320u:0);}
    return v;
}
static int hexval(char c){
    if(c>='0'&&c<='9')return c-'0';
    if(c>='A'&&c<='F')return c-'A'+10;
    if(c>='a'&&c<='f')return c-'a'+10;
    return -1;
}
static bool number(const char *s,unsigned radix,uint32_t *v){
    if(!s||!*s)return false;
    uint32_t n=0;
    for(;*s;s++){int d=hexval(*s);
        if(d<0||(unsigned)d>=radix||n>(UINT32_MAX-(unsigned)d)/radix)return false;
        n=n*radix+(unsigned)d;
    }
    *v=n;return true;
}
static bool close_stage(void){
    active=false;
    if(f_close(&file)!=FR_OK){failed=true;return false;}
    return true;
}
static bool cancel(void){
    if(!active)return !failed;
    if(!close_stage())return false;
    if(f_unlink(temp)!=FR_OK){failed=true;return false;}
    return true;
}
static void command(bool allowed){
    char *op=strtok(line," "),*a=strtok(NULL," "),*b=strtok(NULL," "),
         *c=strtok(NULL," "),*extra=strtok(NULL," "),*tail=strtok(NULL," ");
    if(!op)return;
    if(!strcmp(op,"PING")&&!a){say("PICO-PC 2\n");return;}
    if(!strcmp(op,"INFO")&&!a){say("FW " STR(ATARI_FW_MAJOR) "." STR(ATARI_FW_MINOR) "." STR(ATARI_FW_PATCH) "\n");return;}
    if(!strcmp(op,"ABORT")&&!a){say(cancel()?"OK\n":"ERR SD\n");return;}
    if(failed){say("ERR SD\n");return;}
    if(!allowed){say("ERR BUSY\n");return;}
    if(!strcmp(op,"PUT")||!strcmp(op,"PUTR")){
        uint8_t raw[13]={0};char safe[13];uint32_t len,hash;FILINFO info;
        if(active){say("ERR BUSY\n");return;}
        if(!a||!b||strlen(b)>12||!c||!extra||tail||strlen(extra)!=8||
           !number(c,10,&len)||len>MAX_BYTES||!number(extra,16,&hash)){
            say("ERR ARG\n");return;
        }
        memcpy(raw,b,strlen(b));
        if(!xfer_name(raw,safe)||!strcmp(safe,"SERPART.BAK")){say("ERR NAME\n");return;}
        const char *dir=NULL;
        updating=!strcmp(a,"UPDATE");
        if(!strcmp(a,"TRANSFER"))dir="0:/TRANSFER/";
        else if(!strcmp(a,"MIDI")){
            const char *ext=strrchr(safe,'.');
            if(!ext||strcmp(ext,".MID")||!len||len>65536u){say("ERR MIDI\n");return;}
            dir="0:/MIDI/";
        }else if(updating){
            if(strcmp(safe,"ATARISIO.UPD")||len<4144u||len>UPDATE_MAX||(len-48u)%4096u){
                say("ERR UPDATE\n");return;
            }
            dir="0:/UPDATE/";
        }else{say("ERR DIR\n");return;}
        replace=!strcmp(op,"PUTR");
        strcpy(dest,dir);strcat(dest,safe);
        strcpy(temp,dir);strcat(temp,"SERPART.TMP");
        strcpy(backup,dir);strcat(backup,"SERPART.BAK");
        FRESULT st=f_stat(dest,&info);
        if(st==FR_OK && (!replace||(info.fattrib&(AM_DIR|AM_RDO)))){
            say("ERR EXISTS\n");return;
        }
        if(st!=FR_OK&&st!=FR_NO_FILE){say("ERR SD\n");return;}
        replace=st==FR_OK;
        if(f_stat(backup,&info)!=FR_NO_FILE){say("ERR RECOVERY\n");return;}
        if(f_open(&file,temp,FA_WRITE|FA_CREATE_NEW)!=FR_OK){say("ERR STAGE\n");return;}
        if(updating)fw_invalidate_package();
        size=len;offset=0;want_crc=hash;crc=UINT32_MAX;active=true;touch();
        say("OK\n");return;
    }
    if(!active){say("ERR STATE\n");return;}
    if(!strcmp(op,"DATA")){
        uint32_t pos;uint8_t data[BLOCK];unsigned n;
        if(!a||!b||c||!number(a,10,&pos)||pos!=offset||
           !(n=(unsigned)strlen(b))||n>2*BLOCK||(n&1)||n/2>size-offset){
            say("ERR ARG\n");return;
        }
        n/=2;
        for(unsigned i=0;i<n;i++){int hi=hexval(b[2*i]),lo=hexval(b[2*i+1]);
            if(hi<0||lo<0){say("ERR HEX\n");return;}
            data[i]=(uint8_t)((hi<<4)|lo);
        }
        UINT written=0;
        if(f_write(&file,data,n,&written)!=FR_OK||written!=n){
            cancel();say("ERR WRITE\n");return;
        }
        crc=crc_add(crc,data,n);offset+=n;touch();say("OK\n");return;
    }
    if(!strcmp(op,"END")&&!a){
        if(offset!=size||~crc!=want_crc){cancel();say("ERR CRC\n");return;}
        bool synced=f_sync(&file)==FR_OK;
        bool closed=close_stage();
        if(!synced||!closed){failed=true;say("ERR SD\n");return;}
        /* Keep the old file until the verified stage is closed. FatFs
         * rename is not power-loss atomic; preserve recovery files on error. */
        if(replace&&f_rename(dest,backup)!=FR_OK){failed=true;say("ERR BACKUP\n");return;}
        if(f_rename(temp,dest)!=FR_OK){
            if(replace)(void)f_rename(backup,dest);
            failed=true;say("ERR RECOVERY\n");return;
        }
        if(replace&&f_unlink(backup)!=FR_OK){failed=true;say("ERR RECOVERY\n");return;}
        say("OK\n");return;
    }
    say("ERR CMD\n");
}
void pc_serial_init(void){
    uart_init(PC,115200);uart_set_format(PC,8,1,UART_PARITY_NONE);
    uart_set_hw_flow(PC,false,false);
    gpio_set_function(4,GPIO_FUNC_UART);gpio_set_function(5,GPIO_FUNC_UART);
    gpio_pull_up(5);
}
void pc_serial_poll(bool allowed){
    if(active&&time_us_64()>=deadline){cancel();used=0;discard=false;}
    /* Bounded receive polling. The PC waits for a response to each line.
     * FatFs calls may still block: use only with the Atari idle. */
    for(unsigned i=0;i<32&&gpio_get(2)&&uart_is_readable(PC);i++){
        uint32_t v=uart_get_hw(PC)->dr;
        if(v&0xf00u){uart_get_hw(PC)->rsr=0;discard=true;continue;}
        char ch=(char)(uint8_t)v;
        if(ch=='\n'){
            if(discard)say("ERR FRAME\n");
            else {line[used]=0;command(allowed);}
            used=0;discard=false;return;
        }
        if(ch=='\r')continue;
        if(ch<32||ch>126||used>=sizeof line-1){discard=true;continue;}
        if(!discard)line[used++]=ch;
    }
}
