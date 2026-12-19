// Exercise the patched wifi_reply function with deterministic radio and SD stubs.
#include <stdio.h>
#include <stdint.h>
#include <stdbool.h>
#include <assert.h>
#include <string.h>
enum {PRE,INIT,STA,ONLINE,END,SLOW,NSTAGE};
static int first716,diag_pre,diag_on,diag_end,last_tag,last_arg,mode,lease,length;
static bool sd716_valid,wifi_active,serve,ready,online,want,connected,wide,packed80,editing,echo_limit,waiting_for_time,utc,armed;
static int ntp_due,fail_at,netif_default=1;
static char endpoint[84],echo_result[84],session[84];static uint8_t cache[48];
static struct {bool files,sync;char path[40],host[40];} cfg;
static char *state="TEST";
static int disk_probe(void){sd716_valid=true;return 0;}
static void reset716(void){first716=NSTAGE;}
static int sample716(int n){if(n==fail_at){first716=n;return 129;}return 0;}
static void wifi_start(void){ready=true;sample716(INIT);sample716(STA);}
static void wifi_stop(void){wifi_active=online=serve=ready=false;}
static bool pc_wifi_ready(void){return armed;}
#define report716(a,b) true
#define sio_disk_last_read_error() 0
#define wifi_files(a,b,c) ((void)0)
#define time_us_64() 1
#define key(a) ((void)0)
#define echo_begin(a) ((void)0)
#define echo_cancel() ((void)0)
#define ftp_begin(a) ((void)0)
#define ftp_status() ""
#define drop(a) ((void)0)
#define clock_text(a) ((void)0)
#define console_scrolls() 0
#define wide_update(a) 0
#define console_row(a) 0
#define ip4addr_ntoa(a) "192.168.1.236"
#include "reply.inc"
int main(void){
    uint8_t b[48];
    for(fail_at=0;fail_at<=NSTAGE;fail_at++){
        armed=false;cfg.files=true;
        bool started=wifi_reply(5,88,b);
        if(fail_at==PRE){assert(!started);continue;}
        assert(started&&!serve);online=true;
        assert(wifi_reply(0,89,b)&&b[3]);
        assert(wifi_reply(7,88,b)&&!serve);
        armed=true;cfg.files=false;
        assert(wifi_reply(7,89,b)&&!serve);
        cfg.files=true;
        assert(wifi_reply(7,88,b)&&serve==(fail_at>ONLINE));
        assert(wifi_reply(7,88,b)&&serve==(fail_at>ONLINE)); // repeated SIO request
        assert(wifi_reply(2,89,b)&&!serve&&!wifi_active&&b[7]==16);
        assert(wifi_reply(14,88,b)&&!wifi_active);
    }
    puts("PASS sharing toggle, lock/config, raw fault gate, duplicate, close and report");
}
