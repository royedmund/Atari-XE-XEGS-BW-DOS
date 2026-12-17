// One local request at a time. Never run FatFs inside lwIP callbacks.
#include "wifi.h"
#include "lwip/tcp.h"
#include "pico/stdlib.h"
#include "lwip/netif.h"
#include "local_peer.h"
#include <stdio.h>
#include <string.h>
extern void pc_network(char *cmd,char *reply,bool allowed,bool updates);
extern void pc_network_end(void);
static struct tcp_pcb *listener,*peer;
static uint64_t expires;
static char input[304],output[550],reply[544];
static unsigned used;
static bool pending,failed;
static bool local_peer(const struct tcp_pcb *p){
    struct netif *n=netif_default;
    if(!n||!IP_IS_V4(&p->remote_ip))return false;
    return local_ipv4(lwip_ntohl(ip4_addr_get_u32(netif_ip4_addr(n))),
                      lwip_ntohl(ip4_addr_get_u32(netif_ip4_netmask(n))),
                      lwip_ntohl(ip4_addr_get_u32(ip_2_ip4(&p->remote_ip))));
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
    if(peer||failed||!local_peer(p)){tcp_abort(p);return ERR_ABRT;}
    peer=p;used=0;pending=false;expires=time_us_64()+5000000;
    tcp_err(peer,error_cb);tcp_recv(peer,rx);tcp_nagle_disable(peer);
    static const char hello[]="WF2 LAN\n";
    failed=tcp_write(peer,hello,sizeof hello-1,TCP_WRITE_FLAG_COPY)!=ERR_OK;
    return ERR_OK;
}
void wifi_files(bool allowed,bool enabled,bool updates){
    if(failed||(peer&&(!enabled||!local_peer(peer)||time_us_64()>expires))){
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
    if(used<5||memcmp(input,"WF2 ",4))return;
    pc_network(input+4,reply,allowed,updates);
    reply[strcspn(reply,"\r\n")]=0;
    snprintf(output,sizeof output,"WF2 %s\n",reply);
    if(tcp_write(peer,output,strlen(output),TCP_WRITE_FLAG_COPY)!=ERR_OK)return;
    tcp_output(peer);used=0;failed=pending=false;expires=time_us_64()+15000000;
}
