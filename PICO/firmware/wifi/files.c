// One authenticated request at a time. Never run FatFs inside lwIP callbacks.
#include "wifi.h"
#include "lwip/tcp.h"
#include "pico/stdlib.h"
#include "pico/sha256.h"
#include "pico/rand.h"
#include <stdio.h>
#include <string.h>
extern void pc_network(char *cmd,char *reply,bool allowed,bool updates);
extern void pc_network_end(void);
static struct tcp_pcb *listener,*peer;
static uint64_t expires;
static char input[388],output[620],challenge[33],reply[544];
static unsigned used,seq;
static bool pending,failed;
static const char hex[]="0123456789abcdef";
static void encode(char *p,const uint8_t *data,unsigned len){
    for(unsigned i=0;i<len;i++){*p++=hex[data[i]>>4];*p++=hex[data[i]&15];}
    *p=0;
}
static bool sign_line(char mac[65],const char *key,char side,const char *line){
    // RFC 2104. FILE_KEY is the 64 ASCII characters, case sensitive.
    uint8_t pad[64];char prefix[48];
    snprintf(prefix,sizeof prefix,"%s:%c:%08x:",challenge,side,seq);
    sha256_result_t digest;
    for(unsigned pass=0;pass<2;pass++){
        pico_sha256_state_t sha;
        for(unsigned i=0;i<64;i++)pad[i]=key[i]^(pass?0x5c:0x36);
        if(pico_sha256_start_blocking(&sha,SHA256_BIG_ENDIAN,false)!=PICO_OK)return false;
        pico_sha256_update_blocking(&sha,pad,64);
        if(pass)pico_sha256_update_blocking(&sha,digest.bytes,32);
        else{
            pico_sha256_update_blocking(&sha,(const uint8_t*)prefix,strlen(prefix));
            pico_sha256_update_blocking(&sha,(const uint8_t*)line,strlen(line));
        }
        pico_sha256_finish(&sha,&digest);
    }
    encode(mac,digest.bytes,32);return true;
}
static void error_cb(void *a,err_t err){peer=NULL;failed=true;}
static err_t rx(void *a,struct tcp_pcb *p,struct pbuf *b,err_t err){
    if(!b){failed=true;return ERR_OK;}
    for(struct pbuf *q=b;q;q=q->next)for(unsigned i=0;i<q->len;i++){
        uint8_t c=((uint8_t*)q->payload)[i];
        if(pending||used>=sizeof input-1)failed=true;
        else if(c==10){input[used]=0;pending=true;}
        else if(c<32||c>126)failed=true;
        else input[used++]=c;
    }
    tcp_recved(p,b->tot_len);pbuf_free(b);return ERR_OK;
}
static err_t accept_cb(void *a,struct tcp_pcb *p,err_t e){
    if(!p)return ERR_MEM;
    if(peer||failed){tcp_abort(p);return ERR_ABRT;}
    peer=p;used=seq=0;pending=false;expires=time_us_64()+5000000;
    tcp_err(peer,error_cb);tcp_recv(peer,rx);tcp_nagle_disable(peer);
    uint64_t rnd[2]={get_rand_64(),get_rand_64()};
    encode(challenge,(uint8_t*)rnd,16);
    snprintf(output,sizeof output,"WF1 %s\n",challenge);
    failed=tcp_write(peer,output,strlen(output),TCP_WRITE_FLAG_COPY)!=ERR_OK;
    return ERR_OK;
}
void wifi_files(bool allowed,bool enabled,const char *key,bool updates){
    if(failed||(peer&&(!enabled||time_us_64()>expires))){
        if(peer){tcp_err(peer,NULL);tcp_recv(peer,NULL);tcp_abort(peer);}
        peer=NULL;failed=pending=false;pc_network_end();
    }
    if(!enabled){
        if(listener){tcp_close(listener);listener=NULL;}
        return;
    }
    if(!listener){
        struct tcp_pcb *p=tcp_new();
        if(!p)return;
        if(tcp_bind(p,IP_ADDR_ANY,2350)==ERR_OK)listener=tcp_listen(p);
        if(listener)tcp_accept(listener,accept_cb);else tcp_abort(p);
    }
    if(!peer||!pending)return;
    failed=true;
    if(used<66||input[64]!=' '||seq==0xffffffff)return;
    char mac[65];
    if(!sign_line(mac,key,'Q',input+65))return;
    unsigned diff=0;
    for(unsigned i=0;i<64;i++)diff|=mac[i]^input[i];
    if(diff)return;
    pc_network(input+65,reply,allowed,updates);
    reply[strcspn(reply,"\r\n")]=0;
    if(!sign_line(mac,key,'R',reply))return;
    snprintf(output,sizeof output,"%s %s\n",mac,reply);
    if(tcp_write(peer,output,strlen(output),TCP_WRITE_FLAG_COPY)!=ERR_OK)return;
    tcp_output(peer);seq++;used=0;failed=pending=false;expires=time_us_64()+15000000;
}
