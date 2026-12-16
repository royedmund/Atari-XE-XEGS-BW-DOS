#include "../firmware/wifi/console.h"
#include <assert.h>
#include <string.h>
static uint8_t sent[64];static unsigned count;
void telnet_out(const uint8_t *bytes,unsigned n){memcpy(sent+count,bytes,n);count+=n;}
int main(void){
    Settings cfg;
    char valid[]="[WIFI]\r\nSSID=Test\r\nPASSWORD=a#= bcd!\nFILE_MANAGER=YES\nFILE_KEY=short\n";
    assert(parse_settings(&cfg,valid)&&!cfg.files&&!strcmp(cfg.password,"a#= bcd!"));
    char invalid[]="SSID=Test\nPASSWORD=short\n";
    assert(!parse_settings(&cfg,invalid));
    console_reset();
    uint8_t msg[]={255,253,31,27,'[','?','2','5','l'};
    for(unsigned i=0;i<sizeof msg;i++)console_feed(msg[i]);
    assert(count==12&&sent[7]==40&&sent[9]==24);
    for(int i=0;i<40;i++)console_feed('A');
    console_feed('B');
    uint8_t row[40];
    assert(console_row(row)==0&&row[39]==33);
    assert(console_row(row)==1&&row[0]==34);
    for(int i=0;i<22;i++)console_row(row);
    assert(console_row(row)==255);
    for(const char *p="\033[24;40HZ";*p;p++)console_feed(*p);
    for(int i=0;i<24;i++)if(console_row(row)==23){assert(row[39]==58);return 0;}
    return 1;
}
