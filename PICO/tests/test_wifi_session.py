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
static unsigned starts,stops,enables,polls,lookups,gets,probes,joins;
static bool fail_init,bad_config;
static int mock_link=CYW43_LINK_UP;
static uint8_t disk_error;
bool pc_files_busy(void){return false;}
uint8_t sio_disk_probe_d1(void){probes++;return disk_error;}
uint8_t sio_disk_last_read_error(void){return disk_error;}
static bool files;
static uint64_t now;
static const char text[]="SSID=Lab\nPASSWORD=demo-pass\nAUTOCONNECT=YES\nFILE_MANAGER=YES\n";
#define f_open(...) (bad_config?1:0)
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
typedef uint8_t u8_t;
struct raw_pcb {int dummy;};
static struct raw_pcb probe;
static ip_addr_t router=1;
static int freed;
#define ip_addr_cmp(a,b) (*(a)==*(b))
#define ip_addr_isany(ip) 0
#define ip_addr_ismulticast(ip) 0
#define ip4_addr_isbroadcast(...) 0
#define netif_ip4_gw(...) (&router)
#define inet_chksum(...) 0
#define raw_new(...) (&probe)
#define raw_recv(...)
#define raw_sendto(...) 0
#define raw_remove(...) freed++
#define pbuf_free(...)
#define pbuf_copy_partial(p,b,n,o) (memcpy(b,(uint8_t*)(p)->payload+(o),n),n)
static struct pbuf packet;
#define pbuf_alloc(...) (&packet)
#define pbuf_take(...) 0
#define udp_new() NULL
#define udp_connect(...) 0
#define udp_recv(...)
#define udp_send(...)
#define udp_remove(...)
#define dns_gethostbyname(...) (lookups++,ERR_INPROGRESS)
static uint64_t time_us_64(void){return now;}
#define get_rand_64() 1
#define cyw43_arch_init_with_country(...) (starts++,fail_init?1:0)
#define cyw43_arch_gpio_put(...)
#define cyw43_arch_enable_sta_mode() enables++
#define cyw43_arch_disable_sta_mode() stops++
#define cyw43_arch_poll() polls++
#define cyw43_tcpip_link_status(...) mock_link
#define cyw43_arch_wifi_connect_async(...) (joins++,0)
#define netif_default 1
#define ip4addr_ntoa(...) "192.168.1.31"
static bool armed;
bool pc_wifi_ready(void){return armed;}
void wifi_files(bool ok,bool on,bool updates){files=on;}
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
    assert(wifi_reply(13,88,out)&&!starts&&out[5]==16);
    assert(wifi_reply(2,89,out)&&!starts);
    wifi_poll(true);wifi_poll(false);
    assert(!ready&&!online&&!wifi_active&&!polls&&!starts);
    assert(wifi_reply(5,88,out));wifi_poll(true);
    assert(starts==1&&want&&online&&!files&&!lookups);
    assert(wifi_reply(5,89,out));
    assert(out[5]==6&&out[16]=='1'-32);
    assert(wifi_reply(7,88,out));wifi_poll(true);assert(!files);
    armed=true;
    assert(wifi_reply(7,89,out));wifi_poll(true);assert(files);
    assert(wifi_reply(7,89,out));wifi_poll(true);assert(files);
    now=3000001;wifi_poll(true);
    assert(!wifi_active&&stops==1&&!online&&!files);
    assert(wifi_reply(4,88,out));wifi_poll(true);
    assert(!files&&!lookups);assert(wifi_reply(2,89,out));assert(stops==enables&&!online&&!wifi_active);
    assert(wifi_reply(6,88,out));wifi_poll(true);
    assert(lookups==1&&!files);unsigned before=polls;
    wifi_poll(false);assert(stops==3&&!online&&!ready&&!wifi_active);
    for(int i=0;i<1000;i++){now+=3000;wifi_poll(true);wifi_poll(false);}
    assert(polls==before&&starts==1);
    assert(wifi_reply(8,88,out));wifi_poll(true);assert(!gets);
    assert(wifi_reply(9,89,out));assert(gets==1);
    assert(wifi_reply(2,88,out));assert(stops==enables&&!online&&!wifi_active);
    assert(wifi_reply(10,88,out));wifi_poll(true);
    assert(wifi_reply(155,91,out));assert(echo_pcb&&echo_limit);
    uint8_t bytes[36]={0x45};
    struct pbuf response={.tot_len=36,.payload=bytes};
    memcpy(bytes+20,echo_packet,16);bytes[20]=0;bytes[27]^=1;
    assert(!echo_rx(NULL,&probe,&response,&router));
    bytes[27]^=1;now+=1700;
    assert(echo_rx(NULL,&probe,&response,&router));
    wifi_poll(true);assert(freed==1&&strstr(echo_result,"1.7 MS"));
    assert(wifi_reply(0,88,out));assert(wifi_reply(155,91,out));
    now+=2000000;assert(wifi_reply(0,88,out));now+=1100000;
    wifi_poll(true);assert(!echo_pcb&&strstr(echo_result,"TIMED OUT"));
    assert(wifi_reply(2,89,out));assert(!wifi_active&&!online&&!files);
    assert(wifi_reply(11,88,out)&&out[7]==80&&!out[4]);
    joined(NULL,NULL,0);
    for(const char *p="\033[?25l\033[25;80Hz";*p;p++)console_feed(*p);
    assert(wifi_reply(0,89,out)&&out[4]&&out[5]==49&&out[47]=='z'-32);
    console_feed('\n');
    assert(wifi_reply(0,88,out)&&out[6]==1&&out[5]==255);
    assert(wifi_reply(0,88,out)&&out[6]==1); // retransmit the same scroll
    assert(wifi_reply(0,89,out)&&!out[6]&&out[5]==255);
    console_start(true);
    wide_receive(24);
    for(const char *p="AB\033[3;1HCD";*p;p++)console_feed(*p);
    assert(wifi_reply(12,88,out)&&out[5]==255);
    now+=9000;
    assert(wifi_reply(12,89,out)&&out[5]==254);
    assert(!memcmp(out+8,(uint8_t[]){0,0,1,33,34,4,0,1,35,36,255},11));
    uint8_t saved[48];memcpy(saved,out,48);
    assert(wifi_reply(12,89,out)&&!memcmp(out,saved,48));
    assert(wifi_reply(12,88,out)&&out[5]==255);
    now+=280000;
    assert(wifi_reply(12,89,out)&&out[5]==254&&out[8]==4&&out[9]==1&&out[11]==128);
    wide_receive(100);
    for(const char *p="\033[2J";*p;p++)console_feed(*p);
    now+=36000;wide_receive(100);
    assert(wifi_reply(12,88,out)&&out[5]==254&&out[8]==64&&out[11]==68);
    assert(wifi_reply(2,89,out));
    assert(wifi_reply(4,88,out)&&!out[7]);
    joined(NULL,NULL,0);
    assert(wifi_reply(0,89,out)&&out[5]==0&&out[8]==128);
    assert(wifi_reply(2,88,out));
    assert(stops==enables&&!ready);
    assert(parse_settings(&cfg,(char[]){"SSID=X\nPASSWORD=abcdefgh"}));
    char fixed[]="SSID=X\nPASSWORD=abcdefgh\n[TIME]\nOFFSET=+10\nTIMEZONE=Australia/Sydney";
    char west[]="SSID=X\nPASSWORD=abcdefgh\n[TIME]\nOFFSET=-05";
    char invalid[]="SSID=X\nPASSWORD=abcdefgh\n[TIME]\nOFFSET=+15";
    char fraction[]="SSID=X\nPASSWORD=abcdefgh\n[TIME]\nOFFSET=+10:30";
    char line[41];
    utc=1798725600;clock_base=now; // 2026-12-31 14:00 UTC
    clock_text(line);assert(!strcmp(line,"SYDNEY  2027-01-01  01:00:00"));
    assert(parse_settings(&cfg,fixed));
    clock_text(line);assert(!strcmp(line,"UTC+10  2027-01-01  00:00:00"));
    assert(parse_settings(&cfg,west));
    clock_text(line);assert(!strcmp(line,"UTC-05  2026-12-31  09:00:00"));
    assert(!parse_settings(&cfg,invalid));
    assert(!parse_settings(&cfg,fraction));
    assert(!ready&&stops==enables);
    assert(starts==1);
    bad_config=true;assert(wifi_reply(5,88,out)&&!ready);
    bad_config=false;assert(wifi_reply(1,89,out)&&ready&&starts==1);
    mock_link=0;wifi_poll(true);unsigned j=joins;
    assert(wifi_reply(1,88,out));wifi_poll(true);assert(joins==j);
    mock_link=CYW43_LINK_UP;wifi_poll(true);assert(online);
    assert(wifi_reply(0,89,out)&&diag_on==0);
    disk_error=0x81;assert(wifi_reply(2,89,out)&&diag_end==0x81&&out[5]==16);
    unsigned n=probes;assert(wifi_reply(2,88,out)&&probes==n);
    assert(!ready&&!wifi_active&&stops==enables);
    radio_initialized=false;fail_init=true;disk_error=0;
    assert(wifi_reply(5,88,out)&&!ready);fail_init=false;
    assert(wifi_reply(1,89,out)&&ready&&radio_initialized);
    assert(wifi_reply(2,88,out)&&stops==enables);
}
'''
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        for stub in ['lwip/raw.h','lwip/inet_chksum.h','ff.h','pico/cyw43_arch.h','pico/rand.h','lwip/tcp.h','lwip/udp.h','lwip/netif.h','lwip/dns.h']:
            (root/stub).parent.mkdir(parents=True,exist_ok=True)
            (root/stub).touch()
        # Simulate sector status. The SPI/DMA code is exercised by probe718/host.py.
        (root/'wifi.c').write_text((SRC/'wifi.c').read_text())
        (root/'probe716.h').write_text("""
enum {PRE,INIT,STA,ONLINE,END,SLOW,NSTAGE};
static bool sd716_valid;
static unsigned first716;
static void reset716(void){first716=NSTAGE;}
static unsigned sample716(unsigned n){probes++;if(disk_error)first716=n;return disk_error;}
static bool report716(unsigned n,uint8_t *out){return false;}
""")
        (root/'test.c').write_text(FAKES)
        subprocess.run(['cc','-std=c11','-fsanitize=undefined','-I',str(root),'-I',str(SRC),str(root/'test.c'),str(SRC/'console.c'),'-o',str(root/'test')],check=True)
        subprocess.run([str(root/'test')],check=True)
