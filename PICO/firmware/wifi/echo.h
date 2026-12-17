// One user-requested IPv4 echo at a time. All callbacks run on the SIO core.
#pragma once
#include "lwip/raw.h"
#include "lwip/inet_chksum.h"

static struct raw_pcb *echo_pcb;
static ip_addr_t echo_target;
static unsigned echo_gen;
static uint64_t echo_start, echo_limit;
static char echo_result[41];
static uint8_t echo_packet[16];

static void echo_cancel(void){
    echo_gen++;
    echo_limit=0;
    if(echo_pcb){raw_remove(echo_pcb);echo_pcb=NULL;}
}
static u8_t echo_rx(void *arg,struct raw_pcb *pcb,struct pbuf *p,const ip_addr_t *from){
    uint8_t v,reply[sizeof echo_packet];
    if(!echo_limit||pcb!=echo_pcb||!ip_addr_cmp(from,&echo_target)||
       pbuf_copy_partial(p,&v,1,0)!=1||(v>>4)!=4)return 0;
    unsigned off=(v&15)*4;
    if(off<20||off+sizeof reply!=p->tot_len||
       pbuf_copy_partial(p,reply,sizeof reply,off)!=sizeof reply||
       reply[0]||reply[1]||memcmp(reply+4,echo_packet+4,sizeof reply-4)||
       inet_chksum(reply,sizeof reply))return 0;
    uint64_t now=time_us_64();
    if(now>=echo_limit)return 0;
    unsigned us=(unsigned)(now-echo_start);
    snprintf(echo_result,sizeof echo_result,"REPLY %s  %u.%u MS",
             ip4addr_ntoa(ip_2_ip4(from)),us/1000,(us%1000)/100);
    echo_limit=0; // remove the PCB after lwIP finishes walking its list
    pbuf_free(p);
    return 1;
}
static void echo_dns(const char *host,const ip_addr_t *ip,void *arg){
    if((uintptr_t)arg!=echo_gen||!echo_limit)return;
    if(!ip||ip_addr_isany(ip)||ip_addr_ismulticast(ip)||
       (netif_default&&ip4_addr_isbroadcast(ip_2_ip4(ip),netif_default))){
        strcpy(echo_result,"CHECK HOST OR ADDRESS");echo_limit=0;return;
    }
    echo_target=*ip;
    echo_pcb=raw_new(1);
    if(echo_pcb){
        raw_recv(echo_pcb,echo_rx,NULL);
        uint64_t token=get_rand_64();
        uint8_t *b=echo_packet;
        memset(b,0,sizeof echo_packet);b[0]=8;
        b[4]='P';b[5]='W';b[6]=echo_gen>>8;b[7]=echo_gen;
        memcpy(b+8,&token,8);
        uint16_t sum=inet_chksum(b,sizeof echo_packet);
        memcpy(b+2,&sum,2);
        struct pbuf *p=pbuf_alloc(PBUF_IP,sizeof echo_packet,PBUF_RAM);
        if(p){
            echo_start=time_us_64();echo_limit=echo_start+3000000;
            strcpy(echo_result,"WAITING FOR REPLY");
            bool ok=pbuf_take(p,b,sizeof echo_packet)==ERR_OK&&raw_sendto(echo_pcb,p,ip)==ERR_OK;
            pbuf_free(p);
            if(ok)return;
        }
    }
    strcpy(echo_result,"SEND FAILED");echo_limit=0;
}
static void echo_begin(const char *host){
    if(echo_limit)return;
    echo_cancel();
    if(!online||!netif_default){strcpy(echo_result,"WAIT FOR IP THEN RETRY");return;}
    echo_limit=time_us_64()+8000000;
    void *id=(void*)(uintptr_t)echo_gen;
    if(!*host){echo_dns(NULL,netif_ip4_gw(netif_default),id);return;}
    strcpy(echo_result,"RESOLVING HOST");
    ip_addr_t ip;
    err_t e=dns_gethostbyname(host,&ip,echo_dns,id);
    if(e!=ERR_INPROGRESS)echo_dns(host,e==ERR_OK?&ip:NULL,id);
}
static void echo_poll(uint64_t now){
    if(echo_limit&&(!online||now>=echo_limit)){
        strcpy(echo_result,!online?"WI-FI LOST":echo_pcb?"REQUEST TIMED OUT":"DNS TIMEOUT");
        echo_cancel();
    }else if(!echo_limit&&echo_pcb)echo_cancel();
}
