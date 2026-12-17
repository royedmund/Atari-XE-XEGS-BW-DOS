/* UART1 PC upload, core 0 only. Stop-and-wait ASCII, no unsolicited logs.
 * SIO is unavailable during the explicit upload maintenance session.
 * Do not run Atari applications during PC transfer. */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include "pico/stdlib.h"
#include "hardware/uart.h"
#include "hardware/structs/uart.h"
#include "hardware/irq.h"
#include "pc_sync_state.h"
#ifdef ATARI_PC_TERMINAL
#include "pc_terminal_state.h"
#include "hardware/sync.h"
#endif
#include "ff.h"
#include "pc_serial.h"
#include "xfer_name.h"
#include "transfer_dir.h"
#include "fw_update.h"
#include "sio_disk.h"
#include <stdio.h>

#define PC uart1
#ifdef ATARI_WIFI
#define UPDATE_MAX (1024u*1024u+48u)
static char *network_reply;
static bool network_owns, network_updates;
#else
#define UPDATE_MAX (256u*1024u+48u)
#endif
#define STR1(x) #x
#define STR(x) STR1(x)
#define MAX_BYTES 8388480u
#define BLOCK 128u
static FIL file;
static bool active, failed, discard, replace, updating, reading;
static char temp[32], backup[32];
static char line[300], dest[32];
static unsigned used;
static uint32_t size, offset, want_crc, crc;
static uint64_t deadline;
static unsigned hd_unit,hd_patch_unit;
static bool hd_patch_upload,hd_hold;
static FIL stage_check;
static uint8_t stage_check_bytes[512];
static pc_sync_state sync_session;
#ifdef ATARI_HD_ROLLBACK_TEST
static bool rollback_requested;
#endif
/* UART1 RX must survive the short Atari PCSYNC SIO poll/reply windows.
 * ISR only buffers bytes; parser, protocol and all FatFs remain on core 0. */
#ifdef ATARI_PC_TERMINAL
static term_session terminal;
static uint8_t term_errors; /* bit 0 RX overflow, bit 1 UART error */
#define PC_RX_COUNT 4096u
#else
#define PC_RX_COUNT 1024u
#endif
static volatile uint16_t pc_rx[PC_RX_COUNT];
static volatile unsigned pc_rx_head,pc_rx_tail;
static volatile bool pc_rx_overflow;
static void pc_rx_irq(void){
    while(uart_is_readable(PC)){
        uint32_t v=uart_get_hw(PC)->dr;
        if(v&0xf00u)uart_get_hw(PC)->rsr=0;
        unsigned next=(pc_rx_head+1u)&(PC_RX_COUNT-1u);
        if(next==pc_rx_tail){pc_rx_overflow=true;continue;}
        pc_rx[pc_rx_head]=(uint16_t)v;
        pc_rx_head=next;
    }
}
bool pc_serial_active(void){
#ifdef ATARI_PC_TERMINAL
    if(terminal.state==TERM_RAW)return true;
#endif
    return active||hd_unit||hd_hold||sio_disk_patch_fault()||pcs_locked(&sync_session);
}
#ifdef ATARI_PC_TERMINAL
static void term_reset_rx(void){
    uint32_t irq=save_and_disable_interrupts();
    while(uart_is_readable(PC))(void)uart_get_hw(PC)->dr;
    uart_get_hw(PC)->rsr=0;
    pc_rx_tail=pc_rx_head;pc_rx_overflow=false;
    restore_interrupts(irq);
}
static void term_status(uint8_t *reply){
    memcpy(reply,"TRM!",4);reply[4]=1;reply[5]=(uint8_t)terminal.state;
    reply[6]=term_errors;reply[7]=(uint8_t)terminal.rate;
}
/* Control $69: discover=0, open 9600=1, 19200=2, close=3, 4800=4.
 * TX $6A: one raw byte in AUX1. RX $6B: bounded packet, 64 data bytes.
 * No storage calls, no interpreting terminal bytes as PC commands. */
bool pc_terminal_reply(unsigned cmd,unsigned op,bool allowed,uint8_t *reply,unsigned *length){
    uint64_t now=time_us_64();
    term_expire(&terminal,now);
    *length=8;
    if(cmd==0x69){
        if(op==0){term_status(reply);return true;}
        if(op==3){
            if(!term_close(&terminal))return false;
            uart_tx_wait_blocking(PC);term_reset_rx();term_status(reply);return true;
        }
        bool idle=allowed&&!active&&!hd_unit&&!hd_hold&&!failed&&
            !sio_disk_patch_fault()&&!pcs_locked(&sync_session)&&
            !used&&!discard&&!pc_rx_overflow&&pc_rx_head==pc_rx_tail;
        if(!term_open(&terminal,idle,op,now))return false;
        uart_tx_wait_blocking(PC);
        uart_set_baudrate(PC,op==1?9600:op==2?19200:4800);
        term_reset_rx();term_errors=0;term_status(reply);return true;
    }
    if((cmd!=0x6a&&cmd!=0x6b)||(cmd==0x6b&&op))return false;
    if(!allowed||!term_touch(&terminal,now))return false;
    if(cmd==0x6a){
        uart_putc_raw(PC,(char)(uint8_t)op);
        term_status(reply);return true;
    }
    memset(reply,0,68);reply[0]='T';reply[1]=1;*length=68;
    uint32_t irq=save_and_disable_interrupts();
    if(pc_rx_overflow){term_errors|=1;pc_rx_overflow=false;}
    restore_interrupts(irq);
    unsigned n=0;
    while(n<64&&pc_rx_tail!=pc_rx_head){
        uint16_t v=pc_rx[pc_rx_tail];pc_rx_tail=(pc_rx_tail+1u)&(PC_RX_COUNT-1u);
        if(v&0xf00u){term_errors|=2;continue;}
        reply[4+n++]=(uint8_t)v;
    }
    reply[2]=(uint8_t)n;reply[3]=term_errors;
    return true;
}
#endif
static bool cancel(void);
static bool expired_update(uint64_t now){
    return active && !reading && updating && !pcs_fresh(&sync_session,now);
}
bool pc_sync_reply(unsigned op,bool allowed,uint8_t reply[8]){
    if(op>3)return false;
#ifdef ATARI_PC_TERMINAL
    if(!term_parser_allowed(&terminal))return false;
#endif
    // A late Atari poll must never revive a lapsed upload.
    uint64_t now=time_us_64();
    if(expired_update(now))cancel();
    bool idle=allowed&&!active&&!hd_unit&&!hd_hold&&!failed&&!sio_disk_patch_fault();
    if(op==1){
        if(!pcs_arm(&sync_session,idle&&sio_disk_patch_available(),time_us_64()))return false;
    }else if(op==0){
        pcs_poll(&sync_session,now,allowed&&hd_hold&&!active&&!hd_unit&&!failed);
    }else if(op==2){
        if(!pcs_cancel(&sync_session,idle))return false;
    }else if(!pcs_release(&sync_session))return false;
    memcpy(reply,"SYN!",4);reply[4]=1;reply[5]=(uint8_t)sync_session.state;
    reply[6]=ATARI_FW_MINOR;reply[7]=ATARI_FW_PATCH;
    return true;
}
void pc_sync_service(void){
    if(sync_session.state!=PCS_APPLYING)return;
    /* Only called AFTER the SIO response to a fresh resident-client poll.
       Atari stays in RAM; every normal SIO command remains blocked. */
#ifdef ATARI_HD_ROLLBACK_TEST
    if(rollback_requested){
        rollback_requested=false;
        sync_session.state=sio_disk_patch_arm_test()?PCS_TEST_ARMED:PCS_ERROR;
        return; /* keep hd_hold and all SIO disks locked until physical restart */
    }
#endif
    bool ok=sio_disk_patch_apply_pending();
    pcs_complete(&sync_session,ok);
    if(ok)hd_hold=false;
}
static const char *sync_status(void){
    switch(sync_session.state){
    case PCS_READY:return pcs_fresh(&sync_session,time_us_64())?"SYNC READY\n":"SYNC STALE\n";
    case PCS_REQUESTED:return "SYNC REQUESTED\n";
    case PCS_APPLYING:return "SYNC APPLYING\n";
    case PCS_DONE:return "SYNC INSTALLED\n";
    case PCS_RELEASED:return "SYNC REBOOT_ACK\n";
    case PCS_ERROR:return "SYNC RECOVERY\n";
    case PCS_TEST_ARMED:return "SYNC TEST_ARMED\n";
    default:return "SYNC OFF\n";
    }
}
static void say(const char *s){
#ifdef ATARI_WIFI
    if(network_reply){snprintf(network_reply,544,"%s",s);return;}
#endif
    uart_puts(PC,s);
}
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
/* CRC of the actual closed SD staging file, not just incoming UART bytes. */
static bool verify_stage(void){
    FIL *check=&stage_check;uint8_t *data=stage_check_bytes;UINT n=0;uint32_t total=0,hash=UINT32_MAX;
    if(f_open(check,temp,FA_READ)!=FR_OK)return false;
    bool ok=f_size(check)==size;
    while(ok&&total<size){
        UINT want=(size-total>sizeof stage_check_bytes)?sizeof stage_check_bytes:(UINT)(size-total);
        if(f_read(check,data,want,&n)!=FR_OK||n!=want){ok=false;break;}
        hash=crc_add(hash,data,n);total+=n;
    }
    if(f_close(check)!=FR_OK){failed=true;ok=false;}
    return ok&&total==size&&~hash==want_crc;
}
static bool close_stage(void){
    active=false;reading=false;
    if(f_close(&file)!=FR_OK){failed=true;return false;}
    return true;
}
static bool cancel(void){
    if(!active)return !failed;
    bool was_reading=reading;
    if(!close_stage())return false;
    if(was_reading)return true;
    if(f_unlink(temp)!=FR_OK){failed=true;return false;}
    return true;
}
static void command(char *request,bool allowed){
    char *op=strtok(request," "),*a=strtok(NULL," "),*b=strtok(NULL," "),
         *c=strtok(NULL," "),*extra=strtok(NULL," "),*tail=strtok(NULL," ");
    if(!op)return;
    if(!strcmp(op,"PING")&&!a){say("PICO-PC 2\n");return;}
    if(!strcmp(op,"INFO")&&!a){say("FW " STR(ATARI_FW_MAJOR) "." STR(ATARI_FW_MINOR) "." STR(ATARI_FW_PATCH) "\n");return;}
    if(!strcmp(op,"SDCAPS")&&!a){say("SD TRANSFER MIDI\n");return;}
    if(!strcmp(op,"HDCAPS")&&!a){
        if(sio_disk_patch_fault()||sync_session.state==PCS_ERROR){say("HD RECOVERY\n");return;}
        if(hd_hold){say("HD REBOOT\n");return;}
        char caps[32]="HD";
        for(unsigned unit=2;unit<=4;unit++){
            if(sio_disk_patch_drive_available(unit)) {
                const char *const tags[]={" D2"," D3"," D4"};
                strcat(caps,tags[unit-2]);
            }
        }
        if(strlen(caps)==2)say("HD READONLY\n");
        else{strcat(caps," STAGED\n");say(caps);}
        return;
    }
    if(!strcmp(op,"HDLOCKCAP")&&!a){say("HD LOCK HANDOFF\n");return;}
    if(!strcmp(op,"SYNCSTATUS")&&!a){say(sync_status());return;}
    if(!strcmp(op,"HDTESTCAP")&&!a){
#ifdef ATARI_HD_ROLLBACK_TEST
        say("HD TEST D4 BOOT ROLLBACK\n");
#else
        say("HD TEST DISABLED\n");
#endif
        return;
    }
#ifdef ATARI_HD_ROLLBACK_TEST
    if(!strcmp(op,"HDROLLTEST")&&a&&!strcmp(a,"D4")&&b&&!strcmp(b,"CONFIRM")&&!c){
        if(!allowed||active||hd_unit||failed||sio_disk_patch_fault()||
           !pcs_request(&sync_session,hd_hold,time_us_64())){say("ERR SYNC NOT_READY\n");return;}
        rollback_requested=true;say("OK\n");return;
    }
#endif
    if(!strcmp(op,"HDINSTALL")&&!a){
        if(!allowed||active||hd_unit||failed||sio_disk_patch_fault()||
           !pcs_request(&sync_session,hd_hold,time_us_64())){say("ERR SYNC NOT_READY\n");return;}
        say("OK\n");return;
    }
    if(!strcmp(op,"HDSTATUS")&&!a){
        unsigned result=sio_disk_patch_result();
        say((sio_disk_patch_fault()||sync_session.state==PCS_ERROR)?"HD RECOVERY\n":sync_session.state==PCS_TEST_ARMED?"HD TEST_ARMED\n":hd_hold?"HD PENDING\n":result==1?"HD APPLIED\n":result==2?"HD ROLLEDBACK\n":"HD IDLE\n");
        return;
    }
    if(hd_hold||sio_disk_patch_fault()||sync_session.state==PCS_DONE||sync_session.state==PCS_ERROR){say("ERR REBOOT\n");return;}
    if(!strcmp(op,"ABORT")&&!a){hd_unit=0;say(cancel()?"OK\n":"ERR SD\n");return;}
    if(failed){say("ERR SD\n");return;}
    if(!allowed){say("ERR BUSY\n");return;}
    if(!strcmp(op,"HDBEGIN")){
        uint32_t unit,sectors;uint16_t ss;char out[64];
        if(active||hd_unit){say("ERR BUSY\n");return;}
        if(!a||b||!number(a,10,&unit)||!(unit==1||unit==2||unit==3||unit==4||unit==8)){
            say("ERR ARG\n");return;
        }
        if(!sio_disk_geometry(unit,&sectors,&ss)){say("ERR DRIVE\n");return;}
        hd_unit=unit;touch();
        snprintf(out,sizeof out,"GEOM %lu %u\n",(unsigned long)sectors,(unsigned)ss);say(out);return;
    }
    bool patch_handoff=hd_unit>=2&&hd_unit<=4&&!strcmp(op,"PUT")&&a&&!strcmp(a,"HDPATCH");
    if(hd_unit&&!patch_handoff){
        if(!strcmp(op,"HDEND")&&!a){hd_unit=0;say("OK\n");return;}
        if(!strcmp(op,"HDREAD")){
            uint32_t sector;uint16_t n;uint8_t data[256];char out[540];
            static const char hex[]="0123456789ABCDEF";
            if(!a||b||!number(a,10,&sector)){say("ERR ARG\n");return;}
            if(!sio_disk_read_pc(hd_unit,sector,data,&n)){say("ERR SECTOR\n");return;}
            memcpy(out,"SECTOR ",7);
            for(unsigned i=0;i<n;i++){out[7+2*i]=hex[data[i]>>4];out[8+2*i]=hex[data[i]&15];}
            snprintf(out+7+2*n,sizeof out-7-2*n," %08lX\n",(unsigned long)~crc_add(UINT32_MAX,data,n));
            touch();say(out);return;
        }
        say("ERR BUSY\n");return;
    }
    if(!strcmp(op,"LIST")){
        uint32_t index,len;char name[13],out[64];
        if(active){say("ERR BUSY\n");return;}
        bool midi=a&&!strcmp(a,"MIDI");
        const char *idx=midi?b:a;
        if(!idx||(midi?c!=NULL:b!=NULL)||!number(idx,10,&index)){say("ERR ARG\n");return;}
        unsigned st=transfer_area_entry(index,name,&len,midi);
        if(st==1)say("EOF\n");
        else if(st)say("ERR DIR\n");
        else {snprintf(out,sizeof out,"FILE %s %lu\n",name,(unsigned long)len);say(out);}
        return;
    }
    if(!strcmp(op,"GET")){
        char name[13],path[32],out[40];
        if(active){say("ERR BUSY\n");return;}
        bool midi=a&&!strcmp(a,"MIDI")&&b;
        const char *src=midi?b:a;
        if(!src||(midi?c!=NULL:b!=NULL)||!(midi?pc_midi_name(src,name):transfer_safe_name(src,name))){say("ERR NAME\n");return;}
        strcpy(path,midi?PC_MIDI_DIR:XFER_DIR);strcat(path,name);
        if(midi){
            FILINFO info;
            if(f_stat(path,&info)!=FR_OK||(info.fattrib&(AM_DIR|AM_HID|AM_SYS))){say("ERR OPEN\n");return;}
        }
        if(f_open(&file,path,FA_READ)!=FR_OK){say("ERR OPEN\n");return;}
        if(f_size(&file)>MAX_BYTES){if(f_close(&file)!=FR_OK)failed=true;say("ERR SIZE\n");return;}
        size=(uint32_t)f_size(&file);offset=0;crc=UINT32_MAX;reading=true;active=true;touch();
        snprintf(out,sizeof out,"SIZE %lu\n",(unsigned long)size);say(out);return;
    }
    if(reading){
        if(!strcmp(op,"READ")){
            uint32_t pos;uint8_t data[BLOCK];UINT n=0;char out[2*BLOCK+7];
            static const char hex[]="0123456789ABCDEF";
            if(!a||b||!number(a,10,&pos)||pos!=offset||offset>=size){say("ERR ARG\n");return;}
            UINT count=(size-offset>BLOCK)?BLOCK:(UINT)(size-offset);
            if(f_read(&file,data,count,&n)!=FR_OK||n!=count){cancel();say("ERR READ\n");return;}
            crc=crc_add(crc,data,n);offset+=n;touch();
            memcpy(out,"DATA ",5);
            for(unsigned i=0;i<n;i++){out[5+2*i]=hex[data[i]>>4];out[6+2*i]=hex[data[i]&15];}
            out[5+2*n]='\n';out[6+2*n]=0;say(out);return;
        }
        if(!strcmp(op,"CLOSE")&&!a){
            char out[24];
            if(offset!=size){cancel();say("ERR SIZE\n");return;}
            if(!close_stage()){say("ERR SD\n");return;}
            snprintf(out,sizeof out,"CRC %08lX\n",(unsigned long)(~crc));say(out);return;
        }
        say("ERR STATE\n");return;
    }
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
#ifdef ATARI_WIFI
        if(updating&&network_reply&&!network_updates){say("ERR DISABLED\n");return;}
#endif
        hd_patch_upload=!strcmp(a,"HDPATCH");
        if(hd_patch_upload){
            if(!patch_handoff||strcmp(op,"PUT")||strcmp(safe,"HDWRITE.PND")||len<672u||len>148u+512u*524u||
               (len-148u)%524u||!sio_disk_patch_prepare(hd_unit)){say("ERR WRITELOCK\n");return;}
            dir="0:/TEMP/";
        }else if(!strcmp(a,"TRANSFER"))dir="0:/TRANSFER/";
        else if(!strcmp(a,"MIDI")){
            const char *ext=strrchr(safe,'.');
            if(!ext||strcmp(ext,".MID")||!len||len>65536u){say("ERR MIDI\n");return;}
            dir=PC_MIDI_DIR;
        }else if(updating){
            if(strcmp(safe,"ATARISIO.UPD")||len<4144u||len>UPDATE_MAX||(len-48u)%4096u){
                say("ERR UPDATE\n");return;
            }
            if(!pcs_fresh(&sync_session,time_us_64())){say("ERR SYNC NOT_READY\n");return;}
            dir="0:/UPDATE/";
        }else{say("ERR DIR\n");return;}
        replace=!strcmp(op,"PUTR");
        strcpy(dest,dir);strcat(dest,safe);
        strcpy(temp,dir);strcat(temp,hd_patch_upload?"HDPART.TMP":"SERPART.TMP");
        strcpy(backup,dir);strcat(backup,hd_patch_upload?"HDPART.BAK":"SERPART.BAK");
        FRESULT st=f_stat(dest,&info);
        if(st==FR_OK && (!replace||(info.fattrib&(AM_DIR|AM_RDO))||(!strcmp(a,"MIDI")&&(info.fattrib&(AM_HID|AM_SYS))))){
            say("ERR EXISTS\n");return;
        }
        if(st!=FR_OK&&st!=FR_NO_FILE){say("ERR SD\n");return;}
        replace=st==FR_OK;
        if(f_stat(backup,&info)!=FR_NO_FILE){say("ERR RECOVERY\n");return;}
        if(f_open(&file,temp,FA_WRITE|FA_CREATE_NEW)!=FR_OK){say("ERR STAGE\n");return;}
        if(updating)fw_invalidate_package();
        if(patch_handoff){hd_patch_unit=hd_unit;hd_unit=0;} /* active below retains exclusive ownership */
        size=len;offset=0;want_crc=hash;crc=UINT32_MAX;active=true;touch();
        say("OK\n");return;
    }
    if(!active){say("ERR STATE\n");return;}
    if(expired_update(time_us_64())){
        say(cancel()?"ERR SYNC NOT_READY\n":"ERR SD\n");return;
    }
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
        if(hd_patch_upload){
            const char *reason=NULL;
            if(!verify_stage())reason="STAGE_CRC";
            else if(!sio_disk_patch_validate(temp,hd_patch_unit))reason=sio_disk_patch_detail();
            if(reason){
                if(f_unlink(temp)!=FR_OK)failed=true;
                char msg[64];snprintf(msg,sizeof msg,"ERR PATCH %s\n",reason);say(msg);return;
            }
        }
        // SD flush/close can block. Recheck before touching the old package.
        if(updating&&!pcs_fresh(&sync_session,time_us_64())){
            if(f_unlink(temp)!=FR_OK)failed=true;
            say(failed?"ERR SD\n":"ERR SYNC NOT_READY\n");return;
        }
        /* Keep the old file until the verified stage is closed. FatFs
         * rename is not power-loss atomic; preserve recovery files on error. */
        if(replace&&f_rename(dest,backup)!=FR_OK){failed=true;say("ERR BACKUP\n");return;}
        if(f_rename(temp,dest)!=FR_OK){
            if(replace)(void)f_rename(backup,dest);
            failed=true;say("ERR RECOVERY\n");return;
        }
        if(replace&&f_unlink(backup)!=FR_OK){failed=true;say("ERR RECOVERY\n");return;}
        if(hd_patch_upload)hd_hold=true;
        say("OK\n");return;
    }
    say("ERR CMD\n");
}
void pc_serial_init(void){
    uart_init(PC,115200);uart_set_format(PC,8,1,UART_PARITY_NONE);
    uart_set_hw_flow(PC,false,false);
    gpio_set_function(4,GPIO_FUNC_UART);gpio_set_function(5,GPIO_FUNC_UART);
    gpio_pull_up(5);
    irq_set_exclusive_handler(UART1_IRQ,pc_rx_irq);
    irq_set_enabled(UART1_IRQ,true);
    uart_set_irq_enables(PC,true,false);
}
void pc_serial_poll(bool allowed){
#ifdef ATARI_PC_TERMINAL
    term_expire(&terminal,time_us_64());
    if(!term_parser_allowed(&terminal)){
        if(terminal.state==TERM_QUARANTINE)term_reset_rx();
        return;
    }
#endif
    uint64_t now=time_us_64();
    if(expired_update(now)||((active||hd_unit)&&now>=deadline)){hd_unit=0;cancel();used=0;discard=false;}
#ifdef ATARI_WIFI
    if(network_owns){
        pc_rx_tail=pc_rx_head;
        return;
    }
#endif
    /* Bounded receive polling. The PC waits for a response to each line.
     * FatFs calls may still block: use only with the Atari idle. */
    for(unsigned i=0;i<64&&gpio_get(2)&&pc_rx_tail!=pc_rx_head;i++){
        uint32_t v=pc_rx[pc_rx_tail];pc_rx_tail=(pc_rx_tail+1u)&(PC_RX_COUNT-1u);
        if(pc_rx_overflow){discard=true;pc_rx_overflow=false;}
        if(v&0xf00u){discard=true;continue;}
        char ch=(char)(uint8_t)v;
        if(ch=='\n'){
            if(discard)say("ERR FRAME\n");
            else {line[used]=0;command(line,allowed);}
            used=0;discard=false;return;
        }
        if(ch=='\r')continue;
        if(ch<32||ch>126||used>=sizeof line-1){discard=true;continue;}
        if(!discard)line[used++]=ch;
    }
}

#ifdef ATARI_WIFI
bool pc_wifi_ready(void){
    return pcs_fresh(&sync_session,time_us_64());
}
void pc_network_end(void){
    if(network_owns){
        if(active)cancel();
        hd_unit=0;network_owns=false;used=0;discard=false;
    }
}
void pc_network(char *cmd,char *reply,bool allowed,bool updates){
    if(!allowed){strcpy(reply,"ERR BUSY DEVICE");return;}
    if(strlen(cmd)>=sizeof line){strcpy(reply,"ERR FRAME");return;}
#ifdef ATARI_PC_TERMINAL
    if(!term_parser_allowed(&terminal)){strcpy(reply,"ERR BUSY TERMINAL");return;}
#endif
    // A partial UART line or a framing error is not a transfer. The complete
    // WF2 request has its own buffer. Never take over an open UART file/drive.
    if(!network_owns&&active){strcpy(reply,"ERR BUSY SERIAL_TRANSFER");return;}
    if(!network_owns&&hd_unit){strcpy(reply,"ERR BUSY SERIAL_DRIVE");return;}
    // Keep the final acknowledgement readable while the Atari is restarting.
    if(!pc_wifi_ready() && strcmp(cmd,"SYNCSTATUS") && strcmp(cmd,"HDSTATUS")){
        snprintf(reply,544,"ERR %s",sync_status());return;
    }
    // Hold the transport through the whole connection, including the gaps
    // between PING, HDBEGIN, HDEND and HDINSTALL. Release on TCP close.
    network_owns=true;
    strcpy(reply,"ERR CMD");
    network_updates=updates;
    network_reply=reply;
    command(cmd,allowed);
    network_reply=NULL;
}
#endif
