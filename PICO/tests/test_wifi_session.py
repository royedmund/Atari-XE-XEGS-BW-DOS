"""Run the production session code against mock radio, SD, lwIP and clock functions."""
import tempfile,subprocess
from pathlib import Path
SRC=Path(__file__).resolve().parents[1]/'firmware'/'wifi'
FAKES=r'''
#include <assert.h>
#include <string.h>
#include "wifi.h"
#include "console.h"
typedef int ip_addr_t,err_t,FIL,FRESULT;
typedef unsigned UINT,u16_t;
struct pbuf{struct pbuf *next; unsigned len,tot_len;void *payload;};
enum {ERR_OK=0,FR_OK=0,ERR_ABRT=-1,ERR_INPROGRESS=-2,FA_READ=1,CYW43_LINK_UP=3,
      CYW43_LINK_BADAUTH=-3,CYW43_COUNTRY_AUSTRALIA=1};
static unsigned starts,stops,lookups,gets;
static bool files;
static uint64_t now;
static const char text[]="SSID=Lab\nPASSWORD=demo-pass\nFILE_MANAGER=YES\n"
    "FILE_KEY=0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef\n";
#define f_open(...) 0
#define f_close(...)
#define f_read(f,b,s,n) (memcpy(b,text,sizeof text-1),*(n)=sizeof text-1,0)
#define tcp_arg(...)
#define tcp_err(...)
#define tcp_recv(...)
#define tcp_abort(...)
#define tcp_write(...) 0
#define tcp_recved(...)
#define tcp_nagle_disable(...)
#define tcp_new() NULL
#define tcp_connect(...) 0
#define pbuf_free(...)
#define pbuf_copy_partial(...) 0
#define pbuf_alloc(...) NULL
#define pbuf_take(...)
#define udp_new() NULL
#define udp_connect(...) 0
#define udp_recv(...)
#define udp_send(...)
#define udp_remove(...)
#define dns_gethostbyname(...) (lookups++,ERR_INPROGRESS)
#define time_us_64() now
#define get_rand_64() 1
#define cyw43_arch_init_with_country(...) (starts++,0)
#define cyw43_arch_gpio_put(...)
#define cyw43_arch_enable_sta_mode()
#define cyw43_arch_deinit() stops++
#define cyw43_arch_poll()
#define cyw43_tcpip_link_status(...) CYW43_LINK_UP
#define cyw43_arch_wifi_connect_async(...) 0
#define netif_default 1
#define ip4addr_ntoa(...) "192.168.1.31"
void wifi_files(bool ok,bool on,const char *key,bool updates){files=on;}
void ftp_stop(void){}
void ftp_poll(void){}
void ftp_begin(const Settings *cfg){gets++;}
const char *ftp_status(void){return "";}
#include "wifi.c"
int main(void){
    uint8_t out[48];
    assert(!wifi_active&&!starts);
    assert(!wifi_reply(0,88,out)&&!wifi_reply(7,88,out));
    assert(!starts&&!files);
    assert(wifi_reply(5,88,out));wifi_poll(true);
    assert(starts==1&&!files&&!lookups);
    assert(wifi_reply(0,89,out)&&out[5]==6&&out[16]=='1'-32);
    assert(wifi_reply(7,88,out));wifi_poll(true);assert(files);
    assert(wifi_reply(7,88,out));wifi_poll(true);assert(files);
    now=3000001;wifi_poll(true);
    assert(!wifi_active&&stops==1&&!files);
    assert(wifi_reply(4,88,out));wifi_poll(true);
    assert(!files&&!lookups);assert(wifi_reply(2,89,out));assert(stops==2&&!wifi_active);
    assert(wifi_reply(6,88,out));wifi_poll(true);
    assert(lookups==1&&!files);wifi_poll(false);assert(stops==3);
    assert(wifi_reply(8,88,out));wifi_poll(true);assert(!gets);
    assert(wifi_reply(9,89,out));assert(gets==1);
    assert(wifi_reply(2,88,out));assert(stops==4&&!wifi_active);
}
'''
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        for stub in ['ff.h','pico/cyw43_arch.h','pico/rand.h','lwip/tcp.h','lwip/udp.h','lwip/netif.h','lwip/dns.h']:
            (root/stub).parent.mkdir(parents=True,exist_ok=True)
            (root/stub).touch()
        (root/'test.c').write_text(FAKES)
        subprocess.run(['cc','-std=c11','-fsanitize=undefined','-I',str(root),'-I',str(SRC),str(root/'test.c'),str(SRC/'console.c'),'-o',str(root/'test')],check=True)
        subprocess.run([str(root/'test')],check=True)
