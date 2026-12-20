#include "ftp.h"
#include "wifi.h"
#include "console.h"
#include "display_session.h"
#include "pico/cyw43_arch.h"
#include "pico/rand.h"
#include "lwip/dns.h"
#include "lwip/tcp.h"
#include "lwip/udp.h"
#include "lwip/netif.h"
#include "ff.h"
#include "../sio_disk.h"
#include "../pc_files.h"
#include "probe716.h"
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <stdlib.h>

extern bool pc_wifi_ready(void);
static Settings cfg;
static bool ready,online,want,connected,tx_error,radio_initialized;
/* Read-only, RAM-resident diagnostics: FF = not sampled. */
static uint8_t diag_pre=255,diag_on=255,diag_end=255;
static uint8_t disk_probe(void){return pc_files_busy()?255:sio_disk_probe_d1();}
static const char *state="CHECK WIFI.CFG";
static const char *session="RETURN CONNECT";
static uint64_t retry,timeout,clock_base,ntp_due;
static uint32_t utc;
static bool waiting_for_time;
static unsigned generation,clock_gen;
static struct tcp_pcb *client;
static struct udp_pcb *ntp;
static uint64_t nonce;
static uint8_t last_tag,last_arg,cache[48];
static char endpoint[40];
static unsigned length,mode;
static bool wide,packed80;
static uint64_t burst_start,last_rx,hide_until;
static unsigned burst_bytes;
static void wide_receive(unsigned size){
    uint64_t now=time_us_64();
    if(!burst_bytes)burst_start=now;
    burst_bytes+=size;
    last_rx=now;
    if(burst_bytes>=8)hide_until=now+275000;
}
static unsigned wide_update(uint8_t *out){
    uint64_t now=time_us_64();
    // Coalesce a fragmented redraw, but never starve a continuous stream.
    if(burst_bytes>=8 && now-last_rx<8000 && now-burst_start<35000)return 255;
    burst_bytes=0;
    out[6]=console_scrolls();
    return console_batch(out+8,now<hide_until);
}
static bool editing;
#include "echo.h"

static void drop(const char *msg){
    if(client){tcp_arg(client,NULL);tcp_err(client,NULL);tcp_recv(client,NULL);tcp_abort(client);}
    client=NULL;connected=false;timeout=0;generation++;session=msg;
}
static void lost(void *a,err_t err){client=NULL;drop("LINK CLOSED");}
void telnet_out(const uint8_t *data,unsigned n){
    if(serial80){uart_write_blocking(uart1,data,n);return;}
    if(client&&connected&&tcp_write(client,data,n,TCP_WRITE_FLAG_COPY)!=ERR_OK)tx_error=true;
}
static err_t receive(void *a,struct tcp_pcb *p,struct pbuf *b,err_t err){
    if(!b){drop("DISCONNECTED");return ERR_ABRT;}
    if(wide)wide_receive(b->tot_len);
    for(struct pbuf *q=b;q;q=q->next)
        for(unsigned i=0;i<q->len;i++)console_feed(((uint8_t*)q->payload)[i]);
    tcp_recved(p,b->tot_len);pbuf_free(b);
    if(video&&!tx_error)(void)tcp_output(p);
    return ERR_OK;
}
static err_t joined(void *a,struct tcp_pcb *p,err_t e){
    burst_bytes=0;hide_until=0;packed80=false;
    timeout=0;connected=true;session="ONLINE";if(video)console_size80(tall80);else console_start(wide);tcp_nagle_disable(p);
    return ERR_OK;
}
static unsigned port;
static void resolved(const char *name,const ip_addr_t *ip,void *arg){
    if((uintptr_t)arg!=generation||!online)return;
    if(!ip){drop("DNS FAILED");return;}
    client=tcp_new();
    if(!client){drop("NO SOCKET");return;}
    tcp_err(client,lost);tcp_recv(client,receive);
    if(tcp_connect(client,ip,port,joined)!=ERR_OK)drop("CONNECT FAILED");
}
static void dial(void){
    if(!online){want=true;return;}
    if(connected||timeout)return;
    char host[64];
    strcpy(host,*endpoint?endpoint:cfg.host);
    char *colon=strchr(host,':');
    port=cfg.port;
    if(colon){
        char *end;unsigned long v=strtoul(colon+1,&end,10);
        if(*end||v<1||v>65535){session="INVALID PORT";return;}
        *colon=0;port=v;
    }
    if(!*host){session="TYPE HOST:PORT";return;}
    session="CONNECTING";timeout=time_us_64()+20000000;generation++;
    ip_addr_t ip;
    err_t e=dns_gethostbyname(host,&ip,resolved,(void*)(uintptr_t)generation);
    if(e!=ERR_INPROGRESS)resolved(host,e==ERR_OK?&ip:NULL,(void*)(uintptr_t)generation);
}
static void clock_rx(void *a,struct udp_pcb *u,struct pbuf *p,const ip_addr_t *ip,u16_t src){
    uint8_t b[48];
    if(src==123&&pbuf_copy_partial(p,b,48,0)==48&&(b[0]&7)==4&&(b[0]>>6)!=3&&
       b[1]&&b[1]<16&&!memcmp(b+24,&nonce,8)){
        uint32_t sec=((uint32_t)b[40]<<24)|((uint32_t)b[41]<<16)|(b[42]<<8)|b[43];
        sec-=2208988800u;
        if(sec>1704067200u&&sec<4102444800u){
            waiting_for_time=false;utc=sec;clock_base=time_us_64();ntp_due=clock_base+3600000000ull;
            udp_remove(ntp);ntp=NULL;
        }
    }
    pbuf_free(p);
}
static void clock_dns(const char *s,const ip_addr_t *ip,void *arg){
    if((uintptr_t)arg!=clock_gen||!online||!ip||ntp)return;
    ntp=udp_new();
    if(!ntp)return;
    if(udp_connect(ntp,ip,123)!=ERR_OK){udp_remove(ntp);ntp=NULL;return;}
    udp_recv(ntp,clock_rx,NULL);
    uint8_t data[48]={0x23};
    nonce=get_rand_64();memcpy(data+40,&nonce,8);
    struct pbuf *p=pbuf_alloc(PBUF_TRANSPORT,48,PBUF_RAM);
    if(p){pbuf_take(p,data,48);udp_send(ntp,p);pbuf_free(p);}
}
static void sync_clock(uint64_t now){
    clock_gen++;ntp_due=now+60000000;
    if(ntp){udp_remove(ntp);ntp=NULL;}
    ip_addr_t ip;
    err_t e=dns_gethostbyname(cfg.ntp,&ip,clock_dns,(void*)(uintptr_t)clock_gen);
    if(e!=ERR_INPROGRESS)clock_dns(cfg.ntp,e==ERR_OK?&ip:NULL,(void*)(uintptr_t)clock_gen);
}
static void clock_text(char *line){
    if(!utc){strcpy(line,"TIME   AWAITING NTP");return;}
    time_t t=utc+(time_us_64()-clock_base)/1000000;
    if(cfg.fixed_offset){
        t+=cfg.offset_hours*3600;
        snprintf(line,9,"UTC%+03d  ",cfg.offset_hours);
        strftime(line+8,33,"%Y-%m-%d  %H:%M:%S",gmtime(&t));
        return;
    }
    if(cfg.sydney){
        t+=36000;
        struct tm d=*gmtime(&t);
        // First Sunday, 02:00 standard time for both transitions.
        bool after=d.tm_mday-d.tm_wday>=1&&(d.tm_wday||d.tm_mday>7||d.tm_hour>=2);
        if(d.tm_mon<3||d.tm_mon>9||(d.tm_mon==3&&!after)||(d.tm_mon==9&&after))t+=3600;
    }
    strftime(line,41,cfg.sydney?"SYDNEY  %Y-%m-%d  %H:%M:%S":"UTC     %Y-%m-%d  %H:%M:%S",gmtime(&t));
}
bool wifi_active;
static bool serve;
static uint64_t lease;
void wifi_stop(void){
    end80();
    echo_cancel();
    ftp_stop();
    wifi_files(false,false,false);
    drop("RETURN CONNECT");
    clock_gen++;
    if(ntp){udp_remove(ntp);ntp=NULL;}
    wifi_active=serve=false;mode=0;
    if(ready){
        cyw43_arch_gpio_put(CYW43_WL_GPIO_LED_PIN,0);
        cyw43_arch_disable_sta_mode();
    }
    ready=online=want=wifi_active=serve=false;
    retry=0;tx_error=false;state="CHECK WIFI.CFG";
    memset(&cfg,0,sizeof cfg);
}
static void wifi_start(void){
    if(ready)return;
    static FIL file;
    static char data[1025];
    UINT n=0;
    if(f_open(&file,"0:/WIFI.CFG",FA_READ)!=FR_OK)return;
    FRESULT code=f_read(&file,data,sizeof data,&n);
    f_close(&file);
    bool valid=code==FR_OK&&n<sizeof data&&!memchr(data,0,n)&&parse_settings(&cfg,data);
    memset(data,0,sizeof data);
    if(!valid)return;
    state="RADIO ERROR";
    if(!radio_initialized){
        if(cyw43_arch_init_with_country(CYW43_COUNTRY_AUSTRALIA))return;
        radio_initialized=true;
    }
    sample716(INIT);
    cyw43_arch_enable_sta_mode();
    cyw43_arch_gpio_put(CYW43_WL_GPIO_LED_PIN,1);
    sample716(STA);
    ready=true;want=true;state="OFFLINE";
}
void wifi_poll(bool allowed){
    if(!wifi_active)return;
    if(!allowed||time_us_64()>lease){
        wifi_stop();
        return;
    }
    if(video)poll80(connected);
    if(serial80||!ready)return;
    cyw43_arch_poll();
    uint64_t now=time_us_64();
    int link=cyw43_tcpip_link_status(&cyw43_state,CYW43_ITF_STA);
    online=link==CYW43_LINK_UP;
    if(!online){
        if(client||timeout)drop("WI-FI LOST");
        if(want&&now>=retry){
            retry=now+25000000;state="JOINING";
            if(cyw43_arch_wifi_connect_async(cfg.ssid,cfg.password,CYW43_AUTH_WPA2_AES_PSK))state="JOIN FAILED";
        }else if(link<0)state=link==CYW43_LINK_BADAUTH?"CHECK PASSWORD":"RETRY PENDING";
        else if(!strcmp(state,"CONNECTED"))state="OFFLINE";
    }else{
        state="CONNECTED";
        if(mode==2&&cfg.sync&&now>=ntp_due)sync_clock(now);
        if(timeout&&now>=timeout)drop("TIMEOUT");
        if(tx_error){drop("SEND FAILED");tx_error=false;}
    }
    if(mode==4)echo_poll(now);
    if(mode==3){if(online)ftp_poll();else ftp_stop();}
    wifi_files(allowed,online&&serve&&cfg.files,cfg.updates);
}
static void key(uint8_t c){
    if(connected){
        if(video)console_key(c);
        else if(c==155)telnet_out((uint8_t[]){13,10},serial80?1:2);
        else if(c>=28&&c<=31)telnet_out((uint8_t[]){27,'[',"ABDC"[c-28]},3);
        else{if(c==126)c=8;if(c==127)c=9;if(c<128)telnet_out(&c,1);}
        // Flush once per translated VGA Telnet key, including multi-byte arrows.
        // The stack owns queued data even if output is temporarily blocked.
        if(video && !serial80 && client && !tx_error)(void)tcp_output(client);
        return;
    }
    if(c==27){drop("RETURN CONNECT");editing=false;length=0;endpoint[0]=0;return;}
    if(timeout)return;
    if(c==155){dial();return;}
    if(!editing){editing=true;length=0;}
    if(c==126&&length)length--;
    if(c>=33&&c<126&&length<39)endpoint[length++]=c;
    endpoint[length]=0;
}
bool wifi_reply(uint8_t arg,uint8_t tag,uint8_t *out){
    if((tag&0xfc)!=0x58)return false;
    if(!(tag&2)&&arg>=14&&arg<=20&&!wifi_active)return report716(arg,out);
    if(!(tag&2)&&arg>=14&&arg<=20)return false;
    /* Idempotent exit/query: no radio start, even after an expired session. */
    if(!(tag&2)&&(arg==2||arg==13)){
        if(arg==2&&wifi_active){wifi_stop();diag_end=sample716(END);if(first716<NSTAGE)sample716(SLOW);}
        memset(out,0,48);memcpy(out,"WF1",3);out[5]=16;out[7]=16;
        char line[41];
        snprintf(line,sizeof line,"D1 PRE %02X ON %02X END %02X LAST %02X",
                 diag_pre,diag_on,diag_end,sio_disk_last_read_error());
        for(unsigned i=0;line[i];i++)out[8+i]=(uint8_t)(line[i]-32);
        return true;
    }
    bool launch=!(tag&2)&&(arg>=21&&arg<=26);
    if(wifi_active && video && !(tag&2) && arg && arg!=display_cmd)return false;
    if(launch&&wifi_active&&(!video||display_cmd!=arg))return false;
    if(!wifi_active){
        if(!launch&&((tag&2)||(arg!=4&&arg!=5&&arg!=6&&arg!=8&&arg!=10&&arg!=11)))return false;
        reset716();sd716_valid=false;
        diag_pre=disk_probe();diag_on=diag_end=255;
        if(diag_pre||sample716(PRE))return false;
        if(launch&&!begin80(arg))return false;
        if(!serial80&&!diagnostic80)wifi_start();
        wifi_active=true;last_tag=0;
    }
    if(!(tag&2)&&((arg>=4&&arg<=6)||arg==11)){
        serve=false;
        wifi_files(false,false,false);
    }
    lease=time_us_64()+3000000;
    if(tag==last_tag&&arg==last_arg){memcpy(out,cache,48);return true;}
    last_tag=tag;last_arg=arg;
    memset(out,0,48);memcpy(out,"WF1",3);
    if(tag&2){
        if(mode==1&&!diagnostic80)key(arg);
        else if(mode==4){
            if(arg==155)echo_begin(endpoint);
            else if(arg==27){echo_cancel();length=0;endpoint[0]=echo_result[0]=0;}
            else if(!echo_limit){
                if(arg==126&&length)length--;
                if(arg>=33&&arg<126&&length<39)endpoint[length++]=arg;
                endpoint[length]=echo_result[0]=0;
            }
        }
    }
    else if(arg==1){
        if(!ready)wifi_start();
        if(!online){want=true;/* Do not interrupt an in-flight join. */}
    }
    else if(arg==7&&mode==0&&pc_wifi_ready()){
        serve=cfg.files&&!serve&&first716==NSTAGE;
        if(!serve)wifi_files(false,false,false);
    }
    else if(arg==10){
        mode=4;want=true;length=0;endpoint[0]=echo_result[0]=0;
    }
    else if(arg==8){mode=3;want=true;}
    else if(arg==9&&mode==3&&online)ftp_begin(&cfg);
    else if(arg==6){mode=2;waiting_for_time=false;ntp_due=0;}
    else if(arg==3&&mode==2){want=true;cfg.sync=true;waiting_for_time=true;ntp_due=0;}
    else if(launch||arg==4||arg==11){wide=launch||arg==11;drop("RETURN CONNECT");connected=serial80||diagnostic80;mode=1;editing=false;length=0;endpoint[0]=0;}
    else if(arg==5){mode=0;}
    if(!(tag&2)&&online&&!serve&&!mode&&diag_on==255&&(arg==0||arg==5))diag_on=sample716(ONLINE);
    out[3]=online;out[4]=connected;
    if(mode==1&&wide){
        out[7]=80;
        if(connected && !(tag&2) && arg==12)packed80=true;
        if(connected && !packed80)out[6]=console_scrolls();
    }
    if(video)out[7]=86;
    if(video&&connected){
        out[5]=8;
        char msg[41];
        if(diagnostic80)snprintf(msg,sizeof msg,"  HSYNC       GP%u",15u);
        else if(serial80)snprintf(msg,sizeof msg,"  SERIAL 9600 8N1     RX DROPS %u",rx_drops);
        else snprintf(msg,sizeof msg,"  TELNET  %.29s",*endpoint?endpoint:cfg.host);
        for(unsigned i=0;msg[i]&&i<40;i++)out[8+i]=msg[i]<96?msg[i]-32:msg[i];
    }
    else if(connected)out[5]=(wide&&packed80)?wide_update(out):console_row(out+8);
    else{
        static unsigned row;
        char line[84]={0};
        if(!(tag&2)&&arg==5)row=1; // IP on initial status request
        switch(row++%5){
        case 0:out[5]=4;snprintf(line,sizeof line,"WI-FI   %s",state);break;
        case 1:out[5]=6;snprintf(line,sizeof line,"IP      %s",online&&netif_default?ip4addr_ntoa(netif_ip4_addr(netif_default)):"-");break;
        case 2:out[5]=8;
            if(mode==0&&online&&netif_default)snprintf(line,sizeof line,"GATEWAY %s",ip4addr_ntoa(netif_ip4_gw(netif_default)));
            else if(mode==2&&waiting_for_time)strcpy(line,"TIME   AWAITING NTP");
            else if(mode==2||utc)clock_text(line);
            break;
        case 3:out[5]=13;if(mode==1)snprintf(line,sizeof line,"%s",editing||*endpoint?endpoint:cfg.host);
               else if(mode==4)snprintf(line,sizeof line,"%s",*endpoint?endpoint:"LOCAL GATEWAY");
               else if(mode==3)snprintf(line,sizeof line,"%.39s",cfg.path);
               else if(!mode)snprintf(line,sizeof line,"FILE MANAGER   %s",serve?"ACTIVE":cfg.files?"OFF":"NOT CONFIGURED");break;
        default:out[5]=16;snprintf(line,sizeof line,"%s",mode==1?session:mode==3?ftp_status():mode==4?echo_result:"");break;
        }
        for(unsigned i=0;i<40&&line[i];i++)out[8+i]=line[i]<96?line[i]-32:line[i];
    }
    memcpy(cache,out,48);return true;
}
